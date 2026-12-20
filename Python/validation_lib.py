from collections.abc import Callable, Collection, Iterator
from dataclasses import InitVar, dataclass, field
from logging import ERROR, WARNING, getLogger
from os import getenv
from typing import ClassVar, Protocol, Self

from lxml.etree import _Element, _ElementTree

IGNORE_WARNINGS: list[str] = [w.strip().lower() for w  in getenv("IGNORE_WARNINGS", "").split(",")]

LOGGER = getLogger("Publication Details Validator")

type GetTargets = Callable[[_Element], Iterator[_Element]]


class ValidatorFn(Protocol):
    def __call__(self, el: _Element, /) -> bool:
        ...
@dataclass
class Validator:
    _validators: ClassVar[dict[str, Self]] = {}
    validator_fn: ValidatorFn
    selector: InitVar[str | None] = None
    get_targets: InitVar[ GetTargets | None] = None
    fail_on_warning: bool = False
    tags: set[str] = field(default_factory=set)

    def __post_init__(self, selector: str | None, get_targets: GetTargets | None):
        if selector is None and get_targets is None:
            raise TypeError("At least one of selector or get_targets must be provided to Validator")
        if selector is not None and get_targets is not None:
            # Make a combined get targets which &'s the results 
            def _get_targets(el: _Element) -> Iterator[_Element]:
                sub_getter: GetTargets = get_targets
                yield from set(el.findall(selector)) & set(sub_getter(el))
                  
        
        elif selector is not None:
            def _get_targets(el: _Element) -> Iterator[_Element]:
                yield from el.findall(selector)
        else:
            # Selector is None, get_targets is not
            _get_targets = cast(GetTargets, get_targets)
        self._get_targets: GetTargets = _get_targets

    def validate(self, tree: _ElementTree, fail_on_warning: bool | None = None) -> bool:
        fail_on_warning = fail_on_warning if fail_on_warning is not None else self.fail_on_warning
        failures = []
        warnings = []
        for element in self._get_targets(tree):
            try:
                valid = self.validator_fn(element)
            except ValidationFailure as exc:
                if exc.level >= ERROR or fail_on_warning and exc.level >= WARNING:
                    failures.append(exc)
                elif exc.level == WARNING and not fail_on_warning:
                    warnings.append(exc)
                continue
            except ExceptionGroup as exc:
                if not fail_on_warning:
                    warnings += [sub_exc for sub_exc in exc.exceptions if sub_exc.level <= WARNING]
                    failures += [sub_exc for sub_exc in exc.exceptions if sub_exc.level > WARNING]
                else:
                    failures += exc.exceptions
                continue
            except BaseException as exc:
                failures.append(exc)
                continue
            else:
                if not valid:
                    failures.append(ValidationFailure(f"Failed to validate element {element}"))
        if warnings:
            LOGGER.warning("Warnings found during validation:\n\t%s", "\n\t".join(str(w) for w in warnings if w.__class__.__name__.lower() not in IGNORE_WARNINGS))
        if failures:
            raise ExceptionGroup(f"Validation failed with {len(failures)} errors", failures)

        return True

    @classmethod
    def add(cls, v: Self, name: str):
        if name in cls._validators:   
            raise KeyError("May not have two validators with same name. Use `name=` arg on the validator decorator to give specific names")
        cls._validators[name] = v


    @classmethod
    def get_validators(cls, tags: Collection[str] | None = None) -> dict[str, Self]:
        if tags is not None:
            tags = set(tags)
        return {
            n: v for n, v in cls._validators.items() 
            if tags is None  or v.tags & tags
        }

def validator(
        item_getter: str | GetTargets, name: str | None = None, tags:Collection[str] | None = None
    ) -> Callable[[ValidatorFn], ValidatorFn]:

    """
    # `@validator(item_getter, [name])
    parametric decorator (Does not work if called without args) which registers
    the designated function as a decorator
    """
    match item_getter:
        case Callable():
            def final_decorator(fn: ValidatorFn, name=name)-> ValidatorFn:
                name = fn.__name__.lstrip("validate_") if name is None else name
                Validator.add(Validator(fn, get_targets=item_getter), name)
                return fn
        case str():
            
            def final_decorator(fn: ValidatorFn, name=name)-> ValidatorFn:
                name = fn.__name__ if name is None else name
                Validator.add(Validator(fn, selector=item_getter), name)
                return fn
        case _:
            raise TypeError("`item_getter` (First arg to `validator()` must be either a selector string, or a GetTargets callable)")
    return final_decorator



class ValidationFailure(Exception):
    def __init__(self, msg, level = ERROR)-> None:
        self.level = level
        super().__init__(msg)