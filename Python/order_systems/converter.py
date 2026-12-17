"""
order_systems.converter - translator and validator for BookOrderSystems.xml
"""

from multiprocessing import freeze_support
from pathlib import Path

from BibleOrgSysGlobals import (
    addStandardOptionsAndProcess,
    closedown,
    setup,
)

PROGRAM_NAME = "Book Order Systems Converter"
SHORT_PROGRAM_NAME = "BookOrderSystemsConverter"
PROGRAM_VERSION = "0.0.1"
LAST_MODIFIED_DATE = "2026-12-12"
from .types import _FROM_PACKAGE, OrderSystems


def main():
    freeze_support() # Multiprocessing support for frozen Windows executables

    # Configure basic Bible Organisational System (BOS) set-up
    parser = setup( SHORT_PROGRAM_NAME, PROGRAM_VERSION, LAST_MODIFIED_DATE )
    parser.add_argument("source_file", type=Path, nargs="?", default=_FROM_PACKAGE)
    addStandardOptionsAndProcess( parser, exportAvailable=True)
    parsed = parser.parse_args()
    order_systems = OrderSystems.load_from_xml(parsed.source_file)
    if parsed.export:
        print(order_systems.export_json())
        order_systems.export_json()


if __name__ == '__main__':
    main()
    closedown( PROGRAM_NAME, PROGRAM_VERSION )
# end of BiblePublicationsDetails.py
