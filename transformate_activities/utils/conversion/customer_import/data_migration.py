"""
FBDI Customer Data Migration - Main Application

This is the main orchestration module that coordinates all the data processing components.
All configuration values, models, utilities, and processing logic have been modularized
into separate files for better maintainability.

Modules:
- config.py: All configuration values (API keys, file paths, batch identifiers, etc.)
- models.py: Data models (SequentialOSRGenerator, CustomerHierarchy)
- utils.py: Utility functions (date formatting, column classification, etc.)
- data_processor.py: Data processing logic (hierarchy creation, column mapping)
- csv_generator.py: FBDI CSV generation logic
- ai_mapping.py: AI-based column mapping generation
- content/sheet_name_map.json: Sheet name to camelCase mappings
"""

import pandas as pd
import json
from config.config import (
    OSR_MAPS_FILE_NAME, OSR_PADDING, SKIP_SHEETS
)
from .osr_generator import SequentialOSRGenerator
from .data_processor import create_customer_hierarchy
from .csv_generator import create_fbdi_csv
from utils.common.generate_mapping import generate_mappings
from utils.common.storage import save_file
from io import BytesIO
from werkzeug.datastructures import FileStorage
from utils.common.load_template_file import load_input_and_template_files
from common_lib.utils.logger import setup_logger

def save_osr_mappings(hierarchy, file_group_id):
    """
    Save OSR mappings to file for reference.

    Args:
        hierarchy (CustomerHierarchy): Customer hierarchy with OSR data
    """
    osr_dump = {
        "parties": {
            k: {"party_key": v['party_key']} 
            for k, v in hierarchy.parties.items()
        },
        "accounts": {
            k: {
                "account_key": v['account_key'], 
                "party_osr": v['party_osr']
            } 
            for k, v in hierarchy.accounts.items()
        },
        "sites": {
            k: {
                "site_key": v['site_key'], 
                "account_site_osr": v['account_site_osr'], 
                "account_osr": v['account_osr'], 
                "party_osr": v['party_osr'], 
                "location_osr": v['location_osr'], 
                "purposes": v.get('purposes', [])
            } 
            for k, v in hierarchy.sites.items()
        }
    }

    osr_json = json.dumps(osr_dump, indent=2, ensure_ascii=False)
    buffer = BytesIO(osr_json.encode("utf-8"))
    osr_file = FileStorage(stream=buffer, filename=OSR_MAPS_FILE_NAME, content_type="application/json")

    save_file(osr_file, file_group_id, OSR_MAPS_FILE_NAME)


def process_sheets_to_csv(output_columns, hierarchy, mappings, source_data_cache, batch_identifier):
    """
    Process all sheets and generate CSV files.
    
    Args:
        output_columns (dict): Output column structure
        hierarchy (CustomerHierarchy): Customer hierarchy
        mappings (dict): Column mappings
        source_data_cache (dict): Source data cache
        
    Returns:
        list: List of created CSV files
    """
    csv_files = []
    
    for sheet_name in output_columns.keys():
        # Skip instruction sheets
        if sheet_name.strip().lower() in SKIP_SHEETS:
            continue
            
        try:
            csv_file = create_fbdi_csv(
                sheet_name, hierarchy, mappings, 
                output_columns, source_data_cache, batch_identifier
            )
            if csv_file:
                csv_files.append(csv_file)
                
        except Exception as e:
            logger = setup_logger(__name__)
            logger.error("Error creating CSV for %s: %s", sheet_name, e)
    
    return csv_files


def migrate_customers_data_for_fbdi(input_file=None, file_group_id=None, batch_identifier=None, module_name="CustomerImport"):
    """
    Main orchestration function for FBDI Customer Data Migration.
    
    This function coordinates all the processing steps:
    1. Load input and template files
    2. Generate or load column mappings
    3. Create customer hierarchy with OSRs
    4. Generate FBDI CSV files
    5. Package everything into a ZIP file
    """
    logger = setup_logger(__name__)
    logger.info("Starting FBDI Customer Data Migration...")
    
    try:

        xls_input, input_columns, output_columns = load_input_and_template_files(input_file, file_group_id, module_name="CustomerImport")
        # Load or generate mappings
        mappings = generate_mappings(input_columns, output_columns, batch_identifier, module_name="CustomerImport", file_group_id=file_group_id)
        
        # Load source data into cache
        source_data_cache = {
            sheet: pd.read_excel(xls_input, sheet_name=sheet)
            for sheet in xls_input.sheet_names
        }
        
        # Create customer hierarchy with sequential OSRs
        osr_gen = SequentialOSRGenerator(padding=OSR_PADDING)
        logger.info("Creating customer hierarchy with sequential OSRs...")
        hierarchy = create_customer_hierarchy(source_data_cache, osr_gen, batch_identifier)
        
        # Save OSR mappings for reference
        save_osr_mappings(hierarchy, file_group_id)
        
        # Process all sheets and generate CSV files
        return (
            mappings,
            process_sheets_to_csv(
                output_columns, hierarchy, mappings, source_data_cache, batch_identifier
            )
        )

    except Exception as e:
        logger = setup_logger(__name__)
        logger.error("Error in main processing: %s", e)
        raise
