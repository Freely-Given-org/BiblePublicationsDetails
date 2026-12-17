# Bible Publications Details Source XML

[BiblePublicationsDetails.xml](BiblePublicationsDetails.xml) is the master data file.
[BiblePublicationsDetails.rnc](BiblePublicationsDetails.rnc) is its schema (RELAX NG Compact Syntax),
which also includes the commands for checking the data file.

## Fields

The source XML file has an OSIS-style header at the beginning.

Each `BiblePublication` entry has a `type` attribute, which is one of:

- `original`: a text in the original languages
- `translation`: a translation
- `revision`: a revision of an earlier translation
- `edition`: a particular printing or publication of one of the above

The fields can be in any order. Only the first three are compulsory.

| Field | Multiple? | Description |
| --- | --- | --- |
| `referenceAbbreviation` | | The unique code, e.g., `KJB-1611` |
| `languageCode` | | IETF BCP 47 language tag (see below) |
| `publicationName` | Yes | Name, with its own language tag in the `lang` attribute |
| `alternativeAbbreviations` | | Other codes in use, separated by commas (no spaces), e.g., `KJV,AV` |
| `recommendedAlternativeAbbreviation` | | A suggested code if the publisher’s own code is too long or clashes |
| `publisherName` | Yes | May have a `lang` attribute |
| `publisherLink` | | Website of the publisher |
| `translator` | Yes | Person or organisation |
| `derivedFrom` | Yes | `referenceAbbreviation` of a text which this one was translated or revised from |
| `usesText` | Yes | `referenceAbbreviation` of the text in this edition |
| `completionDate` | | Year |
| `publicationDate` | | Year (or `???` if not known) |
| `copyright` | | Copyright notice |
| `licence` | | |
| `versificationSystem` | | Name of a BibleOrgSys system (or `None` or `Unknown`) |
| `punctuationSystem` | | Name of a BibleOrgSys system (or `None` or `Unknown`) |
| `bookOrderSystem` | | Name of a BibleOrgSys system (or `None` or `Unknown`). The books in `includesBooks` must all be in this system, and in the same order |
| `booksNamesSystem` | | Name of a BibleOrgSys system |
| `includesBooks` | | BibleOrgSys three-character book codes, separated by spaces |
| `webLink` | Yes | |
| `comment` | Yes | |

## Languages and writing systems

Languages are [IETF BCP 47 language tags](https://en.wikipedia.org/wiki/IETF_language_tag).
Use the shortest ISO 639 code, so `en` for English but `grc` for Ancient Greek.

If a language is written in more than one script, add the
[ISO 15924](https://en.wikipedia.org/wiki/ISO_15924) script code to specify the writing system,
e.g., `sr-Cyrl` or `sr-Latn` for Serbian.
Leave it off if there’s only one usual script, so `en` not `en-Latn`.

## KJB or KJV

We use `KJB` (King James Bible) for our codes, with `KJV` as an alternative abbreviation.
Other publishers’ own names and codes are left as they are, e.g., `AKJV`.

The `KJB` versification system is called `KJV` inside BibleOrgSys.
