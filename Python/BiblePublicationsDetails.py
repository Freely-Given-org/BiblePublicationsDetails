#!/usr/bin/env -S uv run
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MPL-2.0
#
# BiblePublicationsDetails.py
#
# Module handling BiblePublicationsDetails
#
# Copyright (C) 2010-2026 Robert Hunt
# Author: Robert Hunt <Freely.Given.org+BOS@gmail.com>
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""
Module handling BiblePublicationsDetails.

This is only the registry of publications.
The BibleOrganisationalSystem class which combines these details with the matching
    versification, book order, book names, and punctuation systems is in BibleOrgSys.

BiblePublicationsDetails class:
    __init__( self )
    loadData( self, XMLFileOrFilepath=None )
    __str__( self )
    __len__( self )
    __contains__( self, abbreviation )
    getAvailableAbbreviations( self, includeAlternatives=False )
    getPublication( self, abbreviation, suppressErrors=False )
    getPublicationValue( self, abbreviation, valueName, suppressErrors=False )
"""
import json
import logging
from pathlib import Path
from typing import Any, Self

import BibleOrgSysGlobals
from BibleOrgSysGlobals import fnPrint, vPrint

LAST_MODIFIED_DATE = '2026-12-16' # by RJH
SHORT_PROGRAM_NAME = "BiblePublicationsDetails"
PROGRAM_NAME = "Bible Publications Details handler"
PROGRAM_VERSION = '0.40'
PROGRAM_NAME_VERSION = f'{SHORT_PROGRAM_NAME} v{PROGRAM_VERSION}'

DEBUGGING_THIS_MODULE = False


JSON_FILEPATH = Path( __file__ ).resolve().parent.parent.joinpath( 'derivedFiles/BiblePublicationsDetails_Tables.json' )



class BiblePublicationsDetails:
    """
    Class for handling BiblePublicationsDetails.

    This class doesn't deal at all with XML, only with Python dictionaries, etc.
    """

    def __init__( self ) -> None:
        """
        Constructor:
        """
        self.__dataDict:dict[str,dict[str,Any]] = {} # Key is the extended abbreviation, e.g., 'KJB-1611_translation'
        self.__indexDict:dict[str,list[str]] = {} # Key is the abbreviation, e.g., 'KJB-1611'
        self.__alternativesDict:dict[str,str] = {} # Key is an alternative abbreviation, e.g., 'KJV-1611'
    # end of BiblePublicationsDetails.__init__


    def loadData( self, XMLFileOrFilepath=None ) -> Self:
        """
        Loads the derived JSON file (if not done already),
            or else the given XML file.
        """
        if not self.__dataDict: # Don't do this unnecessarily
            if XMLFileOrFilepath is None:
                vPrint( 'Info', DEBUGGING_THIS_MODULE, f"Loading JSON file {JSON_FILEPATH}…" )
                with open( JSON_FILEPATH, 'rt', encoding='utf-8' ) as jsonFile:
                    self.__dataDict, self.__indexDict, _combinedIndexDict = json.load( jsonFile )
            else: # We have to load the XML (much slower)
                from BiblePublicationsDetailsConverter import BiblePublicationsDetailsConverter
                bpdc = BiblePublicationsDetailsConverter().loadAndValidate( XMLFileOrFilepath )
                self.__dataDict, self.__indexDict, _combinedIndexDict = bpdc.importDataToPython()
            for details in self.__dataDict.values():
                for alternativeAbbreviation in details.get( 'alternativeAbbreviations', () ):
                    if alternativeAbbreviation not in self.__indexDict: # a real entry always has priority
                        self.__alternativesDict.setdefault( alternativeAbbreviation, details['referenceAbbreviation'] )
        elif XMLFileOrFilepath is not None:
            logging.warning( f"Bible publications details are already loaded -- your given filepath of {XMLFileOrFilepath!r} was ignored" )
        return self # So this command can be chained after the object creation
    # end of BiblePublicationsDetails.loadData


    def __str__( self ) -> str:
        """
        This method returns the string representation of the Bible publications details.
        """
        result = f"BiblePublicationsDetails object\n  Number of entries = {len(self.__dataDict)}"
        if BibleOrgSysGlobals.verbosityLevel > 1: # Do a bit of extra analysis
            for possibleType in BibleOrgSysGlobals.ALLOWED_ORGANISATIONAL_TYPES:
                count = sum( 1 for details in self.__dataDict.values() if details['type']==possibleType )
                if count: result += f"    {count} {possibleType}(s)"
        return result
    # end of BiblePublicationsDetails.__str__


    def __len__( self ) -> int:
        """ Return the number of loaded publications. """
        return len( self.__dataDict )
    # end of BiblePublicationsDetails.__len__


    def __contains__( self, abbreviation:str ) -> bool:
        """ Return True if we have this abbreviation (including alternative abbreviations). """
        return abbreviation in self.__dataDict or abbreviation in self.__indexDict or abbreviation in self.__alternativesDict
    # end of BiblePublicationsDetails.__contains__


    def getAvailableAbbreviations( self, includeAlternatives:bool=False ) -> list[str]:
        """ Returns a list of the available abbreviations. """
        return list( self.__indexDict ) + ( list( self.__alternativesDict ) if includeAlternatives else [] )
    # end of BiblePublicationsDetails.getAvailableAbbreviations


    def getPublication( self, abbreviation:str, suppressErrors:bool=False ) -> dict[str,Any]|None:
        """
        Accepts combined abbreviations (like KJB-1611_translation), basic abbreviations (like KJB-1611),
            or alternative abbreviations (like KJV-1611).

        Returns the details dictionary or None.
        """
        fnPrint( DEBUGGING_THIS_MODULE, f"getPublication( {abbreviation!r} )" )
        assert abbreviation and isinstance( abbreviation, str )

        if abbreviation in self.__dataDict: return self.__dataDict[abbreviation] # we found the combined abbreviation
        abbreviation = self.__alternativesDict.get( abbreviation, abbreviation )
        if abbreviation in self.__indexDict:
            extendedAbbreviations = self.__indexDict[abbreviation]
            if len(extendedAbbreviations) == 1: return self.__dataDict[extendedAbbreviations[0]]
            for possibleType in BibleOrgSysGlobals.ALLOWED_ORGANISATIONAL_TYPES: # Steps through in priority order
                if (extendedAbbreviation := f'{abbreviation}_{possibleType}') in self.__dataDict:
                    return self.__dataDict[extendedAbbreviation]
        if not suppressErrors: logging.error( f"No {abbreviation!r} in Bible Publications Details" )
        return None
    # end of BiblePublicationsDetails.getPublication


    def getPublicationValue( self, abbreviation:str, valueName:str, suppressErrors:bool=False ) -> Any:
        """
        Gets a value for the publication, e.g., 'languageCode'.

        Doesn't look in the texts which this publication uses or is derived from.

        Returns None if it's not there.
        """
        assert valueName and isinstance( valueName, str )
        details = self.getPublication( abbreviation, suppressErrors )
        if details is None: return None
        if valueName not in details and not suppressErrors:
            logging.error( f"{abbreviation} Bible publication has no {valueName} specified" )
        return details.get( valueName )
    # end of BiblePublicationsDetails.getPublicationValue
# end of BiblePublicationsDetails class



def briefDemo() -> None:
    """
    Main program to handle command line parameters and then run what they want.
    """
    BibleOrgSysGlobals.introduceProgram( __name__, PROGRAM_NAME_VERSION, LAST_MODIFIED_DATE )

    bpd = BiblePublicationsDetails().loadData()
    vPrint( 'Normal', DEBUGGING_THIS_MODULE, bpd ) # Just print a summary
    vPrint( 'Info', DEBUGGING_THIS_MODULE, f"Available abbreviations are: {bpd.getAvailableAbbreviations()}" )

    for testString in ( 'NIV', 'KJB', 'KJB-1611_translation', 'KJV-1638', 'NRSVUE', ):
        vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"\n{testString}: {bpd.getPublication( testString )}" )
# end of BiblePublicationsDetails.briefDemo

def fullDemo() -> None:
    """
    Full demo to check class is working
    """
    briefDemo()
# end of BiblePublicationsDetails.fullDemo

if __name__ == '__main__':
    from multiprocessing import freeze_support
    freeze_support() # Multiprocessing support for frozen Windows executables

    # Configure basic set-up
    parser = BibleOrgSysGlobals.setup( SHORT_PROGRAM_NAME, PROGRAM_VERSION, LAST_MODIFIED_DATE )
    BibleOrgSysGlobals.addStandardOptionsAndProcess( parser )

    fullDemo()

    BibleOrgSysGlobals.closedown( PROGRAM_NAME, PROGRAM_VERSION )
# end of BiblePublicationsDetails.py
