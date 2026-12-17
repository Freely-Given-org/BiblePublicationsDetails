from dataclasses import asdict, dataclass, field
from enum import Enum
from importlib.resources import files
from json import dump, dumps
from pathlib import Path
from typing import Literal, Self

import rnc2rng
from BibleOrgSysGlobals import (
    BOS_DERIVED_DATAFILES_FOLDERPATH,
    BOS_SOURCE_BASE_FOLDERPATH,
)
from lxml import etree


class _Sentinel(Enum):
    FROM_PACKAGE = "FROM_PACKAGE"
_FROM_PACKAGE = _Sentinel.FROM_PACKAGE


OUT_BASE_NAME = BOS_DERIVED_DATAFILES_FOLDERPATH.joinpath("book_order", "BookOrderSystems")
DEFAULT_SOURCE = BOS_SOURCE_BASE_FOLDERPATH.joinpath("sourceXML", "BookOrderSystems.xml")

@dataclass
class OrderSystem:
    name: str
    canonical: list[str]
    deuterocanonical: list[str] = field(default_factory=list)
    apocryphal: list[str] = field(default_factory=list)
    combined: list[str] = field(init=True, default=None)

    def post_init(self):
        if self.combined is None:
            self.combined = self.canonical + self.deuterocanonical + self.apocryphal

        
    @classmethod
    def load(cls, element) -> Self:
        return cls(
            element.find("systemName").text,
            *[[book.get("abbrev") for book in element.find(this_list).findall("book")] for this_list in ["canonical", "deuterocanonical", "apocryphal", "combined"] if element.find(this_list) is not None]
        )

    def as_dict(self) -> dict[str, list[str]]:
        return asdict(self)

    def as_json(self) -> str:
        return dumps(self.as_dict())

class OrderSystems(list[OrderSystem]):
    def export_json(self, filepath=None):
        if filepath is None:
            filepath = OUT_BASE_NAME.with_suffix(".json")
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with filepath.open('w', encoding="utf-8") as fh:
            dump(dict((os.name, os.as_dict()) for os in self), fh)

    @classmethod
    def validate_with_rnc(cls, xml_doc: etree.ElementTree, xml_path: Path|Literal[_Sentinel.FROM_PACKAGE] = _FROM_PACKAGE):
        if xml_path is _FROM_PACKAGE:
            schema_text = files('order_systems.source_data').joinpath("BookOrderSystems.rnc").read_text()
        else:
            rnc_path = xml_path.with_suffix("rnc")
            schema_text = rnc_path.read_text()
        
        rnc_schema = rnc2rng.loads(schema_text)

        rng_xml_string = rnc2rng.dumps(rnc_schema)

        # 2. Load the converted schema into lxml
        relaxng_doc = etree.fromstring(rng_xml_string.encode())
        relaxng = etree.RelaxNG(relaxng_doc)

        if relaxng.validate(xml_doc):
            print("XML is valid!")
        else:
            print("Validation failed:")
            for error in relaxng.error_log:
                raise ValueError(f"Line {error.line}:  Col {error.column}: [{error.type_name}] {error.message}")

    @classmethod
    def load_from_xml(cls, xml_path: Path|Literal[_Sentinel.FROM_PACKAGE]=_FROM_PACKAGE) -> Self:
        if xml_path is _FROM_PACKAGE:
            xml_bytes = files('order_systems.source_data').joinpath('BookOrderSystems.xml').read_bytes()
        else:
            xml_bytes = xml_path.read_bytes()
        parser = etree.XMLParser(dtd_validation=True)

        try:
            xml_doc = etree.fromstring(xml_bytes, parser)
            print("XML is valid!")
        except etree.XMLSyntaxError as exc:
            print("Validation failed:", exc)
            raise exc
        cls.validate_with_rnc(xml_doc, xml_path)
        return cls(OrderSystem.load(sys_el) for sys_el in xml_doc.findall("BookOrderSystem"))
