# Bible Publications Details

[![Data checks](https://github.com/Freely-Given-org/BiblePublicationsDetails/actions/workflows/check-data.yml/badge.svg?branch=main)](https://github.com/Freely-Given-org/BiblePublicationsDetails/actions/workflows/check-data.yml)
[![Data licence](https://img.shields.io/github/license/Freely-Given-org/BiblePublicationsDetails?label=data%20licence)](https://github.com/Freely-Given-org/BiblePublicationsDetails/blob/main/LICENSE)
[![Programs licence: MPL-2.0](https://img.shields.io/badge/programs%20licence-MPL--2.0-blue)](https://mozilla.org/MPL/2.0/)

**A detailed registry of Bible originals, translations, revisions, and publications/editions**

This is part of the *Bible Organisational System* (BibleOrgSys or BOS) software package
that has been renamed and separated out as a separate library.
(Formerly this dataset was called *Bible Organisational Systems*.)

This repository is the master copy of this data.
BibleOrgSys includes a copy of [derivedFiles/BiblePublicationsDetails_Tables.json](derivedFiles/BiblePublicationsDetails_Tables.json),
so please make any additions or corrections here, not there.
(The fictional `GENERIC` systems aren’t real publications, so they’re only in BibleOrgSys.)

Also includes short Bible version codes, e.g., KJB for King James Bible
or NIV for New International Version.
However there’s also different translations, revisions, and editions
so KJB-1611 is quite different from KJB-1769.

## Usage

### Data files
The source and derived data files are packaged when  pip builds this package. 
In order to access them in your code, use `importlib.resources.files`:
```
from importlib.resources import files

# Source data is in the `.source_data` subpackage
rnc_content = files('bible_publications_details.source_data').joinpath("BiblePublicationsDetails.rnc").read_text()

# Derived data is in the `.data` subpackage
prev_generated = files("bible_publications_details.data").joinpath("BiblePublicationsDetails_Tables.json").read_text()
```

## History

Most Bible study software displays multiple different Bible versions
and so typically they create their own short reference codes.
However, this is an attempt to provide a registry of codes that publishers can add to (and correct)
and which will be used as a part of the [Bible Reference system](https://github.com/Freely-Given-org/BibleReferences)
and hence the syntax is restrained by compatibility with that.

These version codes can also include other resources like commentaries that also
use B/C/V (book/chapter/verse) structuring. Note however that commentaries and
such-like will generally be assigned longer abbreviations, i.e., Bibles and partial Bibles like New Testaments will be given priority on the shorter codes.

This data was originally hosted [here](https://Freely-Given.org/BibleReference/BibleVersions/) (now archived) and part of [this](https://github.com/Freely-Given-org/BibleOrgSys/blob/main/BibleOrgSys/DataFiles/BibleOrganisationalSystems.xml).

## Aims

- To provide a registry of short (2-8 character) abbreviations for Bible versions or commentaries
- To include both original language Bible texts, translations, revisions, and different printed editions
- Version abbreviations must not contain whitespace (so it’s a single token)
- May contain uppercase and lowercase letters (including any Unicode letters), but the UPPERCASEd version must be unique, i.e., can have MyRV but can’t have both MyRV and MYRV representing different publications
- To avoid clashes when a publisher is looking for new abbreviation (remembering that Bibles are published in many languages), some versions will need to make adjustments -- first in, first served, e.g., if SRV is "Seminary Revised Version" then "Swahili Revised Version" might need to be SwRV
- To be able to have a 4-digit publication year appended as necessary, e.g., KJB-1611
- To be able to have an edition string appended as necessary KJB!MBS_1997_Printing or KJB-1769!MBS_1997_Printing

## Folders

- [sourceXML](sourceXML/): the master data file, its schema, and a description of the fields
- [Python](Python/): programs to check, convert, and use the data
- [derivedFiles](derivedFiles/): files created automatically from the master data file (so don’t edit these)

## Licence

- The data in the [sourceXML](sourceXML/) and [derivedFiles](derivedFiles/) folders is in the public domain ([CC0 1.0](LICENSE)).
- The programs in the [Python](Python/) folder are licensed under the [Mozilla Public License 2.0](https://mozilla.org/MPL/2.0/) (MPL-2.0).
