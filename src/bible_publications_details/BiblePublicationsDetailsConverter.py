#!/usr/bin/env -S uv run
# SPDX-License-Identifier: MPL-2.0
#
# BiblePublicationsDetailsConverter.py
#
# Module handling BiblePublicationsDetails.xml to produce C and Python data tables
#
# Copyright (C) 2010-2026 Robert Hunt
# Author: Robert Hunt <Freely.Given.org+BOS@gmail.com>
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""
Module handling BiblePublicationsDetails.xml to produce C and Python data tables.
"""
import logging
import os.path
import sys
from datetime import datetime
from importlib.resources import files
from pathlib import Path
from xml.etree.ElementTree import ElementTree

from bible_publications_details import BibleOrgSysGlobals
from bible_publications_details.BibleOrgSysGlobals import vPrint

LAST_MODIFIED_DATE = '2026-12-17' # by RJH
SHORT_PROGRAM_NAME = "BiblePublicationsDetailsConverter"
PROGRAM_NAME = "Bible Publications Details converter"
PROGRAM_VERSION = '0.41'
PROGRAM_NAME_VERSION = f'{PROGRAM_NAME} v{PROGRAM_VERSION}'

DEBUGGING_THIS_MODULE = False


REPO_FOLDERPATH = Path( __file__ ).resolve().parent.parent # So it doesn't matter which folder we're run from

# The book order systems are in the BibleOrgSys repository, so we can only check them if it's beside this one
BOOK_ORDERS_FOLDERPATH = REPO_FOLDERPATH.parent.joinpath( 'BibleOrgSys/BibleOrgSys/DataFiles/BookOrders/' )
BOOK_ORDERS_FILENAME_PREFIX = 'BibleBookOrder_'


def loadBookOrders( folderpath:Path=BOOK_ORDERS_FOLDERPATH ) -> dict[str,list[str]]:
    """
    Load the BibleOrgSys book order systems.

    Returns a dictionary of system names with their ordered lists of book codes
        (which is empty if the files can't be found).
    """
    bookOrders = {}
    for filepath in sorted( folderpath.glob( f'{BOOK_ORDERS_FILENAME_PREFIX}*.xml' ) ):
        systemName = filepath.stem.removeprefix( BOOK_ORDERS_FILENAME_PREFIX )
        bookOrders[systemName] = [bookElement.text for bookElement in ElementTree().parse( filepath ).findall( 'book' )]
    if not bookOrders:
        logging.warning( f"Unable to check the book orders because there's no {BOOK_ORDERS_FILENAME_PREFIX}*.xml files in {folderpath}" )
    return bookOrders
# end of loadBookOrders


def findBookOrderProblems( bookList:list[str], systemBookList:list[str] ) -> list[str]:
    """
    Compare the included books with a book order system (which can also contain other books).

    Returns a list of descriptions of any problems.
    """
    problems = []
    if missingBooks := [BBB for BBB in bookList if BBB not in systemBookList]:
        problems.append( f"doesn't contain {' '.join(missingBooks)}" )
    knownBooks = [BBB for BBB in bookList if BBB in systemBookList]
    for BBB1,BBB2 in zip( knownBooks, knownBooks[1:] ):
        if systemBookList.index( BBB2 ) < systemBookList.index( BBB1 ):
            problems.append( f"has {BBB2} before {BBB1}" )
    return problems
# end of findBookOrderProblems


# @singleton # Can only ever have one instance
class BiblePublicationsDetailsConverter:
    """
    Class for handling and converting BiblePublicationsDetails.
    """

    def __init__( self ) -> None:
        """
        Constructor: expects the filepath of the source XML file.
        Loads (and crudely validates the XML file) into an element tree.
        """
        self._folderpath = REPO_FOLDERPATH.joinpath( 'sourceXML/' )
        self._filenameBase = 'BiblePublicationsDetails'

        # These fields are used for parsing the XML
        self._treeTag = 'BiblePublications'
        self._headerTag = 'header'
        self._mainElementTag = 'BiblePublication'

        # These fields are used for automatically checking/validating the XML
        self._compulsoryAttributes = ( 'type', ) # on referenceAbbreviation
        self._optionalAttributes = ()
        self._uniqueAttributes = ()
        self._compulsoryElements = ( 'referenceAbbreviation', 'publicationName', 'languageCode' )
        self._optionalElements = ( 'alternativeAbbreviations', 'recommendedAlternativeAbbreviation',
                                    'completionDate', 'publicationDate', 'copyright',
                                    'versificationSystem', 'punctuationSystem', 'bookOrderSystem', 'booksNamesSystem',
                                    'translator', 'publisherName', 'derivedFrom', 'usesText', 'includesBooks',
                                    'webLink', 'publisherLink', 'licence', 'comment', )
        self._uniqueElements = ( 'referenceAbbreviation', )
        self._allowedMultiple = ( 'publicationName', 'publisherName', 'translator', 'derivedFrom', 'usesText', 'webLink', 'comment', )
        self._languageCodeAttributeName = 'lang' # contains IETF language code
        self._mayHaveLanguageCodeAttribute = ( 'publicationName', 'publisherName' )
        self._defaultLanguageCode = 'en' # if not specified in the XML data file

        # These are fields that we will fill later
        self.title, self.version, self.date = None, None, None
        self.header, self._XMLTree = None, None
        self.__dataDicts = None

        # NOTE: The book codes and the versification and punctuation system names are checked when BibleOrgSys imports this data

        self._defaultOutputFolderpath = REPO_FOLDERPATH.joinpath( 'derivedFiles/' )
    # end of BiblePublicationsDetailsConverter.__init__


    def __str__( self ) -> str:
        """
        This method returns the string representation of a Bible publication.

        @return: the name of a Bible object formatted as a string
        @rtype: string
        """
        result = ""
        if self.title: result += ('\n' if result else '') + self.title
        if self.version: result += ('\n' if result else '') + f"  Version: {self.version}"
        if self.date: result += ('\n' if result else '') + f"  Date: {self.date}"
        result += ('\n' if result else '') + f"  Number of entries = {len(self._XMLTree)}"
        return result
    # end of BiblePublicationsDetailsConverter.__str__


    def __len__( self ) -> int:
        """ Returns the number of items loaded. """
        return len( self._XMLTree )
    # end of BiblePublicationsDetailsConverter.__len__


    def loadAndValidate( self, XMLFileOrFilepath=None ):
        """
        Loads (and crudely validates the XML file) into an element tree.
            Allows the filepath of the source XML file to be specified, otherwise uses the default.
        """
        if self._XMLTree is None: # We mustn't have already have loaded the data
            self._load()
            if BibleOrgSysGlobals.strictCheckingFlag:
                self._validate()
        return self
    # end of BiblePublicationsDetailsConverter.loadAndValidate


    def _load( self, module: str = "bible_publications_details.source_data", filename: str ="BiblePublicationsDetails.xml" ):
        """
        Load the source XML file and remove the header from the tree.
        Also, extracts some useful elements from the header element.
        """
        if not module and not filename:
            raise ValueError("Both `module` and `filename` must be valid strings to package data, or not provided and left as defaults")
        if not module:
            raise ValueError("`module` must be provided to `_load()`")
        if not filename:
            raise ValueError("`filename` must be provided to `_load()`")
        # I'm really not sure why this is mangling?
        self._xml_package_data = files(module).joinpath(filename)
        assert self._XMLTree is None or len(self._XMLTree)==0 # Make sure we're not doing this twice

        vPrint( 'Info', DEBUGGING_THIS_MODULE, f"Loading BiblePublicationsDetails XML file from {self._xml_package_data!r}…" )
        with self._xml_package_data.open() as fh:
            self._XMLTree = ElementTree().parse( fh )
        assert len(self._XMLTree) # Fail here if we didn't load anything at all

        if self._XMLTree.tag  == self._treeTag:
            header = self._XMLTree[0]
            if header.tag == self._headerTag:
                self.header = header
                self._XMLTree.remove( header )
                if len(header)>1:
                    logging.info( "Unexpected elements in header" )
                elif len(header)==0:
                    logging.info( "Missing work element in header" )
                else:
                    work = header[0]
                    if work.tag == "work":
                        self.version = work.find('version').text
                        self.date = work.find('date').text
                        self.title = work.find('title').text
                    else:
                        logging.warning( "Missing work element in header" )
            else:
                logging.warning( f"Missing header element (looking for {self._headerTag!r} tag)" )
        else:
            logging.error( f"Expected to load {self._treeTag!r} but got {self._XMLTree.tag!r}" )
    # end of BiblePublicationsDetailsConverter._load


    def _validate( self ):
        """
        Check/validate the loaded data.
        """
        from collections import defaultdict

        assert len(self._XMLTree)

        uniqueDict = {}
        for elementName in self._uniqueElements: uniqueDict["Element_"+elementName] = []
        for attributeName in self._uniqueAttributes: uniqueDict["Attribute_"+attributeName] = []

        abbreviationList, abbreviationDict = [], {}
        publicationDict = defaultdict(list)
        bookOrders = loadBookOrders()
        for j,element in enumerate(self._XMLTree):
            if element.tag == self._mainElementTag:
                # Check compulsory attributes on this main element
                for attributeName in self._compulsoryAttributes:
                    attributeValue = element.get( attributeName )
                    if attributeValue is None:
                        logging.error( f"Compulsory {attributeName!r} attribute is missing from {element.tag} element in record {j}" )
                    if not attributeValue:
                        logging.warning( f"Compulsory {attributeName!r} attribute is blank on {element.tag} element in record {j}" )

                # Check optional attributes on this main element
                for attributeName in self._optionalAttributes:
                    attributeValue = element.get( attributeName )
                    if attributeValue is not None:
                        if not attributeValue:
                            logging.warning( f"Optional {attributeName!r} attribute is blank on {element.tag} element in record {j}" )

                # Check for unexpected additional attributes on this main element
                for attributeName in element.keys():
                    attributeValue = element.get( attributeName )
                    if attributeName not in self._compulsoryAttributes and attributeName not in self._optionalAttributes:
                        logging.warning( f"Additional {attributeName!r} attribute ({attributeValue!r}) found on {element.tag} element in record {j}" )

                # Check the attributes that must contain unique information (in that particular field -- doesn't check across different attributes)
                for attributeName in self._uniqueAttributes:
                    attributeValue = element.get( attributeName )
                    if attributeValue is not None:
                        if attributeValue in uniqueDict["Attribute_"+attributeName]:
                            logging.error( f"Found {attributeValue!r} data repeated in {attributeName!r} field on {element.tag} element in record {j}" )
                        uniqueDict["Attribute_"+attributeName].append( attributeValue )

                # Create lists and dicts of abbreviations
                referenceAbbreviation, publicationName = element.find('referenceAbbreviation').text, element.find('publicationName').text
                abbreviationList.append( referenceAbbreviation )
                abbreviationDict[referenceAbbreviation] = publicationName
                publicationDict[publicationName].append( referenceAbbreviation )
                try:
                    if alternativeAbbreviationsString := element.find('alternativeAbbreviations').text:
                        for alternativeAbbreviation in alternativeAbbreviationsString.split( ',' ):
                            abbreviationList.append( alternativeAbbreviation )
                            abbreviationDict[alternativeAbbreviation] = publicationName
                            publicationDict[publicationName].append( alternativeAbbreviation )
                except AttributeError: pass
                try:
                    if recommendedAlternativeAbbreviation := element.find('recommendedAlternativeAbbreviation').text:
                        assert recommendedAlternativeAbbreviation in abbreviationDict
                except AttributeError: pass

                # Check compulsory elements
                for elementName in self._compulsoryElements:
                    if element.find( elementName ) is None:
                        logging.error( f"Compulsory {elementName!r} element is missing in record with referenceAbbreviation {referenceAbbreviation!r} (record {j})" )
                    elif not element.find( elementName ).text:
                        logging.warning( f"Compulsory {elementName!r} element is blank in record with referenceAbbreviation {referenceAbbreviation!r} (record {j})" )

                # Check optional elements
                for elementName in self._optionalElements:
                    if element.find( elementName ) is not None:
                        if not element.find( elementName ).text:
                            logging.warning( f"Optional {elementName!r} element is blank in record with referenceAbbreviation {referenceAbbreviation!r} (record {j})" )

                # Check for unexpected additional elements and attributes
                for subelement in element:
                    if subelement.tag not in self._compulsoryElements and subelement.tag not in self._optionalElements:
                        logging.warning( f"Additional {subelement.tag!r} element ({subelement.text!r}) found in record with referenceAbbreviation {referenceAbbreviation!r} (record {j})" )
                    for subattributeName in subelement.attrib:
                        if subattributeName==self._languageCodeAttributeName:
                            if subelement.tag not in self._mayHaveLanguageCodeAttribute:
                                logging.warning( f"Unexpected '{subattributeName}' attribute found on {subelement.tag!r} element ({subelement.text!r}) found in record with referenceAbbreviation {referenceAbbreviation!r} (record {j})" )
                        else: # it's some other attribute name
                            logging.warning( f"Unexpected '{subattributeName}' attribute found on {subelement.tag!r} element ({subelement.text!r}) found in record with referenceAbbreviation {referenceAbbreviation!r} (record {j})" )

                # Check the elements that must contain unique information (in that particular element -- doesn't check across different elements)
                for elementName in self._uniqueElements:
                    if element.find( elementName ) is not None:
                        text = element.find( elementName ).text
                        if text in uniqueDict["Element_"+elementName]:
                            logging.error( f"Found {text!r} data repeated in {elementName!r} element in record with referenceAbbreviation {referenceAbbreviation!r} (record {j})" )
                        uniqueDict["Element_"+elementName].append( text )

                # Special checks of particular fields
                if element.find('includesBooks') is not None:
                    bookList = element.find('includesBooks').text.split()
                    for BBB in bookList:
                        if bookList.count( BBB ) > 1:
                            logging.error( f"Multiple {BBB!r} Bible book codes found in 'includesBooks' in record with referenceAbbreviation {referenceAbbreviation!r} (record {j})" )

                bookOrderSystemName = element.findtext( 'bookOrderSystem' )
                if bookOrders and bookOrderSystemName and bookOrderSystemName not in ('None', 'Unknown'):
                    if bookOrderSystemName not in bookOrders:
                        logging.error( f"Unknown {bookOrderSystemName!r} book order system in record with referenceAbbreviation {referenceAbbreviation!r} (record {j})" )
                    elif element.find('includesBooks') is not None:
                        if problems := findBookOrderProblems( element.find('includesBooks').text.split(), bookOrders[bookOrderSystemName] ):
                            logging.error( f"'includesBooks' doesn't match the book order system in record with referenceAbbreviation {referenceAbbreviation!r} (record {j}): {bookOrderSystemName!r} {', '.join(problems)}" )

            else:
                logging.warning( f"Unexpected element: {element.tag} in record {j}" )

        if DEBUGGING_THIS_MODULE or BibleOrgSysGlobals.debugFlag:
            print( f"\n({len(abbreviationList)}) {abbreviationList=}" )
            print( f"\n({len(abbreviationDict)}) {abbreviationDict=}" )
            print( f"\n({len(publicationDict)}) publicationDict={str(publicationDict).replace('''defaultdict(<class 'list'>, {''','').replace('})','')}" )
    # end of BiblePublicationsDetailsConverter._validate


    def importDataToPython( self ):
        """
        Loads (and pivots) the data (not including the header) into suitable Python containers to use in a Python program.
        (Of course, you can just use the elementTree in self._XMLTree if you prefer.)
        """
        assert len(self._XMLTree)
        if self.__dataDicts: # We've already done an import/restructuring -- no need to repeat it
            return self.__dataDicts

        # We'll create a number of dictionaries with different elements as the key
        dataDict, indexDict, combinedIndexDict = {}, {}, {}
        for element in self._XMLTree:
            bits = {}
            # Get the required information out of the tree for this element
            # Start with the compulsory elements and type attribute
            assert 'referenceAbbreviation' not in self._allowedMultiple
            referenceAbbreviation = element.find('referenceAbbreviation').text
            bits['referenceAbbreviation'] = referenceAbbreviation
            myType = element.get( 'type' )
            bits['type'] = myType
            if myType not in BibleOrgSysGlobals.ALLOWED_ORGANISATIONAL_TYPES:
                logging.error( f"Unrecognized {myType!r} type for {referenceAbbreviation!r} (expected one of {BibleOrgSysGlobals.ALLOWED_ORGANISATIONAL_TYPES})" )
            assert 'publicationName' in self._allowedMultiple
            for publicationNameData in element.findall('publicationName'):
                # print( f"Multiple compulsory {publicationNameData.text=} {publicationNameData.attrib=}")
                try: langCode =  publicationNameData.attrib[self._languageCodeAttributeName]
                except KeyError: langCode = self._defaultLanguageCode
                assert len(publicationNameData.attrib) <= 1, f"Didn't expect other attributes in {publicationNameData.attrib}"
                if 'publicationNames' not in bits: bits['publicationNames'] = [(langCode,publicationNameData.text)]
                else: bits['publicationNames'].append( (langCode,publicationNameData.text) )
            languageCode = element.find('languageCode').text
            assert 'languageCode' not in self._allowedMultiple
            bits['languageCode'] = languageCode

            # Now work on the optional elements
            for name in self._optionalElements:
                for nameData in element.findall(name):
                    if name in self._allowedMultiple: # Put multiple entries into a list
                        if name in self._mayHaveLanguageCodeAttribute: # we need to put duples into the list
                            # print( f"Multiple optional {name=} {nameData.text=} {nameData.attrib=}")
                            try: langCode =  nameData.attrib[self._languageCodeAttributeName]
                            except KeyError: langCode = self._defaultLanguageCode
                            assert len(nameData.attrib) <= 1, f"Didn't expect other attributes in {nameData.attrib}"
                            if name not in bits: bits[name] = [(langCode,nameData.text)]
                            else: bits[name].append( (langCode,nameData.text) )
                        else: # just put the simple values into a list
                            if name not in bits: bits[name] = [nameData.text]
                            else: bits[name].append( nameData.text )
                    else: # Not allowed multiples
                        if name in bits: logging.error( f"Unexpected multiple {name} elements found in {referenceAbbreviation} {myType}" )
                        if name=='includesBooks': # special handling
                            bits['includesBooks'] = nameData.text.split()
                        elif name=='alternativeAbbreviations': bits[name] = nameData.text.split( ',' )
                        else: bits[name] = nameData.text # normal handling
                # print( f"{bits=}")

            extension = '_' + myType
            extendedRA = referenceAbbreviation if referenceAbbreviation.endswith(extension) else (referenceAbbreviation + extension)
            dataDict[extendedRA] = bits
            if referenceAbbreviation in indexDict: indexDict[referenceAbbreviation].append( extendedRA )
            else: indexDict[referenceAbbreviation] = [extendedRA]
            if referenceAbbreviation in combinedIndexDict: combinedIndexDict[referenceAbbreviation].append( extendedRA )
            else: combinedIndexDict[referenceAbbreviation] = [extendedRA]
            if extendedRA != referenceAbbreviation:
                #assert extendedRA not in combinedIndexDict
                if extendedRA in combinedIndexDict: logging.error( f"Found {extendedRA} in combinedIndexDict" )
                combinedIndexDict[extendedRA] = [extendedRA]
        assert len(indexDict) <= len(dataDict)
        assert len(combinedIndexDict) >= len(indexDict)

        if BibleOrgSysGlobals.strictCheckingFlag: # We'll do quite a bit more cross-checking now
            for extendedReferenceAbbreviation,data in dataDict.items():
                #dPrint( 'Quiet', DEBUGGING_THIS_MODULE, extendedReferenceAbbreviation, data )
                systemType = data['type']
                if systemType=='edition':
                    if 'derivedFrom' in data: logging.error( f"{extendedReferenceAbbreviation} shouldn't use 'derivedFrom' {data['derivedFrom']!r}" )
                    if 'usesText' not in data: logging.error( f"{extendedReferenceAbbreviation} doesn't specify 'usesText'" )
                    else: # have a 'usesText' list
                        for textAbbrev in data['usesText']:
                            if textAbbrev not in indexDict: logging.error( f"{extendedReferenceAbbreviation} specifies unknown {textAbbrev!r} text in 'usesText' field" )
                            elif len(indexDict[textAbbrev]) > 1: # it could be ambiguous
                                found = 0
                                for thisType in ('revision','translation','original'): # but not 'edition'
                                    usesTextExtended = textAbbrev + '_' + thisType
                                    if usesTextExtended in dataDict:
                                        foundOne = usesTextExtended
                                        found += 1
                                assert found > 0
                                if found==1: # ah, it's not actually ambiguous
                                    vPrint( 'Info', DEBUGGING_THIS_MODULE, f"Adjusted text used for {extendedReferenceAbbreviation} from the ambiguous {textAbbrev!r} to the extended name {foundOne!r}" )
                                    data['usesText'].remove( textAbbrev)
                                    data['usesText'].append( foundOne )
                                else: logging.warning( f"{extendedReferenceAbbreviation} specifies ambiguous {textAbbrev!r} (could be {indexDict[textAbbrev]}) texts in 'usesText' field" )
                elif systemType=='revision':
                    if 'derivedFrom' not in data: logging.error( f"{extendedReferenceAbbreviation} doesn't specify 'derivedFrom'" )
                    else:
                        for df in data['derivedFrom']:
                            if df not in indexDict: logging.error( f"{extendedReferenceAbbreviation} specifies unknown {df!r} text in 'derivedFrom' field" )
                            elif len(indexDict[df]) > 1: logging.warning( f"{extendedReferenceAbbreviation} specifies ambiguous {df!r} (could be {indexDict[df]}) texts in 'derivedFrom' field" )
                elif systemType=='translation':
                    if 'derivedFrom' not in data: logging.warning( f"{extendedReferenceAbbreviation} doesn't specify 'derivedFrom'" )
                    else:
                        for df in data['derivedFrom']:
                            if df not in indexDict: logging.error( f"{extendedReferenceAbbreviation} specifies unknown {df!r} text in 'derivedFrom' field" )
                            elif len(indexDict[df]) > 1: logging.warning( f"{extendedReferenceAbbreviation} specifies ambiguous {df!r} (could be {indexDict[df]}) texts in 'derivedFrom' field" )

        self.__dataDicts = dataDict, indexDict, combinedIndexDict
        return self.__dataDicts
    # end of importDataToPython


    def outputSummary( self, filepath=None ):
        """
        """
        assert len(self._XMLTree)
        self.importDataToPython()
        assert self.__dataDicts
        dataDict, indexDict, combinedIndexDict = self.__dataDicts

        if not filepath:
            folder = self._defaultOutputFolderpath
            if not os.path.exists( folder ): os.mkdir( folder )
            filepath = os.path.join( folder, f'{self._filenameBase}.md' )
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Output BiblePublicationsDetails summary to {filepath}…" )
        with open( filepath, 'wt', encoding='utf-8' ) as myFile:
            myFile.write( "# Bible Publications Details\n\n" )
            myFile.write( "## Abbreviations (brief summary)\n\n" )
            for abbrev in sorted(indexDict):
                # print( f"{abbrev=} {indexDict[abbrev][0]=}" )
                publicationNames = dataDict[indexDict[abbrev][0]]['publicationNames']
                details = '; '.join( name if langCode=='en' else f'{name} ({langCode})' for langCode,name in publicationNames )
                myFile.write( f"- {abbrev}: {details}\n" )
    # end of outputSummary


    def pickle( self, filepath=None ):
        """
        Writes the information tables to a .pickle file that can be easily loaded into a Python3 program.
        """
        import pickle

        assert len(self._XMLTree)
        self.importDataToPython()
        assert self.__dataDicts

        if not filepath:
            folder = self._defaultOutputFolderpath
            if not os.path.exists( folder ): os.mkdir( folder )
            filepath = os.path.join( folder, self._filenameBase + '_Tables.pickle' )
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Exporting BiblePublicationsDetails to {filepath}…" )
        with open( filepath, 'wb' ) as myFile:
            pickle.dump( self.__dataDicts, myFile )
    # end of pickle


    def exportDataToPython( self, filepath=None ):
        """
        Writes the information tables to a .py file that can be cut and pasted into a Python program.
        """
        def exportPythonDict( theFile, theDict, dictName, keyComment, fieldsComment ):
            """Exports theDict to theFile."""
            theFile.write( f"{dictName} = {{\n  # Key is {keyComment}\n  # Fields are: {fieldsComment}\n" )
            for dictKey in sorted(theDict.keys()):
                theFile.write( f'  {dictKey!r}: {theDict[dictKey]},\n' )
            theFile.write( f"}}\n# end of {dictName}\n\n" )
        # end of exportPythonDict


        assert len(self._XMLTree)
        self.importDataToPython()
        assert self.__dataDicts

        if not filepath: filepath = self._defaultOutputFolderpath.joinpath( self._filenameBase + '_Tables.py' )
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Exporting to {filepath}…" )

        dataDict, indexDict, combinedIndexDict = self.importDataToPython()
        with open( filepath, 'wt', encoding='utf-8' ) as myFile:
            myFile.write( f"# {filepath}\n#\n" )
            myFile.write( f"# This UTF-8 file was automatically generated by BiblePublicationsDetailsConverter.py V{PROGRAM_VERSION} on {datetime.now()}\n#\n" )
            if self.title: myFile.write( f"# {self.title}\n" )
            if self.version: myFile.write( f"#  Version: {self.version}\n" )
            if self.date: myFile.write( f"#  Date: {self.date}\n#\n" )
            myFile.write( f"#   {len(self._XMLTree)} {self._treeTag} entries loaded from the original XML file.\n" )
            #myFile.write( "#   {} {} loaded from the original XML files.\n#\n\n".format( len(self.systems), self._treeTag ) )
            exportPythonDict( myFile, dataDict, "dataDict", "extendedReferenceAbbreviation", "referenceAbbreviation, SBLAbbreviation, OSISAbbreviation, ParatextAbbreviation, ParatextNumberString, nameEnglish (comment only)" )
            exportPythonDict( myFile, indexDict, "indexDict", "referenceAbbreviation", "id, SBLAbbreviation, OSISAbbreviation, ParatextAbbreviation, ParatextNumberString, nameEnglish (comment only)" )
            exportPythonDict( myFile, combinedIndexDict, "combinedIndexDict", "referenceAbbreviation", "id, SBLAbbreviation, OSISAbbreviation, ParatextAbbreviation, ParatextNumberString, nameEnglish (comment only)" )
    # end of exportDataToPython


    def exportDataToJSON( self, filepath=None ):
        """
        Writes the information tables to a .json file that can be easily loaded into a Java program.

        See http://en.wikipedia.org/wiki/JSON.
        """
        import json

        assert len(self._XMLTree)
        self.importDataToPython()
        assert self.__dataDicts

        if not filepath: filepath = self._defaultOutputFolderpath.joinpath( self._filenameBase + '_Tables.json' )
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Exporting to {filepath}…" )
        with open( filepath, 'wt', encoding='utf-8' ) as myFile:
            #myFile.write( "# {}\n#\n".format( filepath ) ) # Not sure yet if these comment fields are allowed in JSON
            #myFile.write( "# This UTF-8 file was automatically generated by BibleBooksCodes.py V{} on {}\n#\n".format( PROGRAM_VERSION, datetime.now() ) )
            #if self.titleString: myFile.write( "# {} data\n".format( self.titleString ) )
            #if self.PROGRAM_VERSION: myFile.write( "#  Version: {}\n".format( self.PROGRAM_VERSION ) )
            #if self.dateString: myFile.write( "#  Date: {}\n#\n".format( self.dateString ) )
            #myFile.write( "#   {} {} loaded from the original XML file.\n#\n\n".format( len(self._XMLTree), self._treeTag ) )
            json.dump( self.__dataDicts, myFile, ensure_ascii=False, indent=2 )
            #myFile.write( "\n\n# end of {}".format( os.path.basename(filepath) ) )
    # end of exportDataToJSON


    def exportDataToC( self, filepath=None ):
        """
        Writes the information tables to a .h file that can be included in c and c++ programs.
        """
        raise Exception( "C export not written yet" )
        def exportPythonDict( theFile, theDict, dictName, structName, fieldsComment ):
            """Exports theDict to theFile."""
            def convertEntry( entry ):
                """Convert special characters in an entry…"""
                result = ""
                for field in entry:
                    if result: result += ", " # Separate the fields
                    if field is None: result += '""'
                    elif isinstance( field, str): result += '"' + str(field).replace('"','\\"') + '"'
                    elif isinstance( field, int): result += str(field)
                    else: logging.error( f"Cannot convert unknown field type {field!r} in entry {entry!r}" )
                return result

            theFile.write( "static struct {} {}[] = {\n  // Fields are {}\n".format( structName, dictName, fieldsComment ) )
            for entry in sorted(theDict.keys()):
                if isinstance( entry, str ):
                    theFile.write( "  {\"{}\", {}},\n".format( entry, convertEntry(theDict[entry]) ) )
                elif isinstance( entry, int ):
                    theFile.write( "  {{}, {}},\n".format( entry, convertEntry(theDict[entry]) ) )
                else:
                    logging.error( f"Can't handle this type of data yet: {entry}" )
            theFile.write( "}; // {}\n\n".format( dictName) )
        # end of exportPythonDict


        assert len(self._XMLTree)
        self.importDataToPython()
        assert self.__dataDicts

        if not filepath: filepath = self._defaultOutputFolderpath.joinpath( self._filenameBase + '_Tables.h' )
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Exporting to {filepath}…" )

        dataDict, indexDict, combinedIndexDict = self.importDataToPython()
        ifdefName = self._filenameBase.upper() + "_Tables_h"
        with open( filepath, 'wt', encoding='utf-8' ) as myFile:
            myFile.write( f"// {filepath}\n//\n" )
            myFile.write( f"// This UTF-8 file was automatically generated by BiblePublicationsDetailsConverter.py V{PROGRAM_VERSION} on {datetime.now()}\n//\n" )
            if self.title: myFile.write( f"// {self.title}\n" )
            if self.version: myFile.write( f"//  Version: {self.version}\n" )
            if self.date: myFile.write( f"//  Date: {self.date}\n//\n" )
            myFile.write( f"//   {len(self._XMLTree)} {self._treeTag} loaded from the original XML file.\n//\n\n" )
            myFile.write( f"#ifndef {ifdefName}\n#define {ifdefName}\n\n" )
            exportPythonDict( myFile, IDDict, "IDDict", "{int id; char* refAbbrev; char* SBLAbbrev; char* OSISAbbrev; char* PTAbbrev; char* PTNum; char* EngName;}", "id (sorted), referenceAbbreviation, SBLAbbreviation, OSISAbbreviation, ParatextAbbreviation, ParatextNumberString, nameEnglish (comment only)" )
            exportPythonDict( myFile, RADict, "RADict", "{char* refAbbrev; int id; char* SBLAbbrev; char* OSISAbbrev; char* PTAbbrev; char* PTNum; char* EngName;}", "referenceAbbreviation (sorted), SBLAbbreviation, OSISAbbreviation, ParatextAbbreviation, ParatextNumberString, id, nameEnglish (comment only)" )
            exportPythonDict( myFile, SBLDict, "SBLDict", "{char* SBLAbbrev; int id; char* refAbbrev; char* OSISAbbrev; char* PTAbbrev; char* PTNum; char* EngName;}", "SBLAbbreviation (sorted), ReferenceAbbreviation, OSISAbbreviation, ParatextAbbreviation, ParatextNumberString, id, nameEnglish (comment only)" )
            exportPythonDict( myFile, OADict, "OADict", "{char* OSISAbbrev; int id; char* refAbbrev; char* SBLAbbrev; char* PTAbbrev; char* PTNum; char* EngName;}", "OSISAbbreviation (sorted), ReferenceAbbreviation, SBLAbbreviation, ParatextAbbreviation, ParatextNumberString, id, nameEnglish (comment only)" )
            exportPythonDict( myFile, PADict, "PADict", "{char* PTAbbrev; int id; char* refAbbrev; char* SBLAbbrev; char* OSISAbbrev; char* PTNum; char* EngName;}", "ParatextAbbreviation (sorted), referenceAbbreviation, SBLAbbreviation, OSISAbbreviation, ParatextNumberString, id, nameEnglish (comment only)" )
            exportPythonDict( myFile, PNDict, "PNDict", "{char* PTNum; int id; char* PTAbbrev; char* refAbbrev; char* SBLAbbrev; char* OSISAbbrev; char* EngName;}", "ParatextNumberString (sorted), ParatextAbbreviation, referenceAbbreviation, SBLAbbreviation, OSISAbbreviation, id, nameEnglish (comment only)" )
            myFile.write( f"#endif // {ifdefName}\n" )
    # end of exportDataToC
# end of BiblePublicationsDetailsConverter class


class ErrorCounter( logging.Handler ):
    """
    Counts the logged errors, so that we can return a failure exit code (which is needed for CI).
    """
    def __init__( self ) -> None:
        super().__init__( level=logging.ERROR )
        self.count = 0

    def emit( self, record ) -> None:
        self.count += 1
# end of ErrorCounter class



def briefDemo() -> None:
    """
    Main program to handle command line parameters and then run what they want.
    """
    BibleOrgSysGlobals.introduceProgram( __name__, PROGRAM_NAME_VERSION, LAST_MODIFIED_DATE )

    bpdc = BiblePublicationsDetailsConverter().loadAndValidate()
    vPrint( 'Normal', DEBUGGING_THIS_MODULE, bpdc ) # Print a summary

    if BibleOrgSysGlobals.strictCheckingFlag:
        bpdc.importDataToPython() # This also checks the derivedFrom and usesText links between entries

    if BibleOrgSysGlobals.commandLineArguments.export:
        bpdc.outputSummary()
        bpdc.pickle() # Produce a pickle output file
        bpdc.exportDataToJSON() # Produce a json output file
        bpdc.exportDataToPython() # Produce the .py tables
        # bosc.exportDataToC() # Produce the .h and .c tables
# end of fullDemo

def fullDemo() -> None:
    """
    Full demo to check class is working
    """
    briefDemo()
# end of fullDemo

def main():
    from multiprocessing import freeze_support
    freeze_support() # Multiprocessing support for frozen Windows executables

    # Configure basic set-up
    parser = BibleOrgSysGlobals.setup( SHORT_PROGRAM_NAME, PROGRAM_VERSION, LAST_MODIFIED_DATE )
    BibleOrgSysGlobals.addStandardOptionsAndProcess( parser, exportAvailable=True )

    errorCounter = ErrorCounter()
    logging.getLogger().addHandler( errorCounter )

    fullDemo()

    BibleOrgSysGlobals.closedown( PROGRAM_NAME, PROGRAM_VERSION )

    if errorCounter.count:
        sys.exit( f"FAILED: {errorCounter.count} error(s) logged (use --errors to display them)" ) # Exit code is 1

if __name__ == "__main__":
    main()
