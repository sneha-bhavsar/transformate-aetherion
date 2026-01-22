"""
Utility functions for FBDI Customer Data Migration

Contains:
- File processing utilities
- Data formatting functions
- Column classification helpers
- Date formatting utilities
"""

import pandas as pd
from datetime import datetime
from config.config import (
    EXCLUDED_COLUMNS, BLANK_IDENTIFIER_COLUMNS,
    PARTY_KEYS, ACCOUNT_KEYS, SITE_KEYS, LOCATION_KEYS,
    SITE_PURPOSE_KEYS, SITE_USE_TYPE_KEYS, SITE_USE_ID_KEYS,
    PARTY_SHEET_KEYWORDS, ACCOUNT_SHEET_KEYWORDS, SITE_SHEET_KEYWORDS
)
from common_lib.utils.logger import setup_logger

logger = setup_logger(__name__)


def is_source_system_col(colname: str) -> bool:
    """
    Check if a column is a source system column.
    
    Args:
        colname (str): Column name to check
        
    Returns:
        bool: True if it's a source system column
    """
    c = colname.strip().lower()
    
    # Exclude specific columns that contain "source system" but aren't source system columns
    if c == "party site use original system":
        return False
        
    return (
        (c.endswith("source system") or c.endswith("original system")) 
        and not c.endswith("source system reference") 
        and c != "party site use original system"
    )


def is_system_reference_col(colname: str) -> bool:
    """
    Check if a column is a system reference column.
    
    Args:
        colname (str): Column name to check
        
    Returns:
        bool: True if it's a system reference column
    """
    return colname.strip().lower().endswith("system reference")


def should_exclude_column(colname: str) -> bool:
    """
    Check if a column should be excluded from processing.
    
    Args:
        colname (str): Column name to check
        
    Returns:
        bool: True if the column should be excluded
    """
    col_lower = str(colname).strip().lower()
    return any(excluded in col_lower for excluded in EXCLUDED_COLUMNS)


def shift_all_columns_left(template_cols, sheet_name):
    """
    Shift columns left by removing excluded columns and adding placeholders.
    
    Args:
        template_cols (list): Original template columns
        sheet_name (str): Name of the sheet being processed
        
    Returns:
        list: Processed column list with shifts applied
    """
    original_count = len(template_cols)
    filtered_cols = []
    
    for i, col in enumerate(template_cols):
        if should_exclude_column(col):
            logger.info("  Excluding column at position %s: '%s'", i+1, col)
        else:
            filtered_cols.append(col)

    shift_amount = original_count - len(filtered_cols)
    if shift_amount > 0:
        logger.info("  Shifting ALL columns left by %s positions", shift_amount)
        # Add placeholder columns to maintain original count
        while len(filtered_cols) < original_count:
            filtered_cols.append("")
        return filtered_cols
    else:
        return template_cols


def get_entity_key(row, possible_keys):
    """
    Extract entity key from row data using a list of possible key names.
    
    Args:
        row: Data row (pandas Series or dict-like object)
        possible_keys (list): List of possible key column names
        
    Returns:
        str or None: Found entity key value or None if not found
    """
    for key in possible_keys:
        # Get columns from row
        columns = row.index if hasattr(row, 'index') else row.keys()
        
        for col in columns:
            # Normalize column name for comparison (remove spaces and underscores)
            normalized_col = str(col).lower().replace('_', '').replace(' ', '')
            normalized_key = key.replace('_', '')
            
            if normalized_col == normalized_key:
                value = row[col]
                if pd.notna(value) and str(value).strip():
                    return str(value).strip()
                    
    return None


def get_party_key(row):
    """Get party key from row data."""
    return get_entity_key(row, PARTY_KEYS)


def get_account_key(row):
    """Get account key from row data."""
    return get_entity_key(row, ACCOUNT_KEYS)


def get_site_key(row):
    """Get site key from row data."""
    return get_entity_key(row, SITE_KEYS)


def get_location_key(row):
    """Get location key from row data."""
    return get_entity_key(row, LOCATION_KEYS)


def get_site_purpose(row):
    """Get site purpose from row data."""
    return get_entity_key(row, SITE_PURPOSE_KEYS)


def get_site_use_type(row):
    """Get site use type from row data."""
    return get_entity_key(row, SITE_USE_TYPE_KEYS)

def get_site_use_id(row):
    """Get site use ID from row data."""
    return get_entity_key(row, SITE_USE_ID_KEYS)


def classify_sheet_type(sheet_name):
    """
    Classify sheet type based on sheet name keywords.
    
    Args:
        sheet_name (str): Name of the sheet
        
    Returns:
        str: Sheet type ('party', 'account', 'site', 'unknown')
    """
    sheet_lower = sheet_name.lower()
    
    if any(keyword in sheet_lower for keyword in PARTY_SHEET_KEYWORDS):
        return 'party'
    elif any(keyword in sheet_lower for keyword in ACCOUNT_SHEET_KEYWORDS):
        return 'account'
    elif any(keyword in sheet_lower for keyword in SITE_SHEET_KEYWORDS):
        return 'site'
    else:
        return 'unknown'


def has_column_keywords(row, keywords):
    """
    Check if row contains columns with specific keywords.
    
    Args:
        row: Data row (pandas Series or dict-like object)
        keywords (list): List of keywords to search for
        
    Returns:
        bool: True if any column contains the keywords
    """
    if hasattr(row, 'to_dict'):
        row_dict = row.to_dict()
    else:
        row_dict = row
        
    columns = [str(col).lower() for col in row_dict.keys()]
    return any(keyword in col for col in columns for keyword in keywords)


def normalize_column_name(col_name):
    """
    Normalize column name for comparison.
    
    Args:
        col_name (str): Column name to normalize
        
    Returns:
        str: Normalized column name (lowercase, no spaces/underscores)
    """
    return str(col_name).lower().replace('_', '').replace(' ', '')


def is_blank_identifier_column(col_name):
    """
    Check if column should be left blank (identifier columns).
    
    Args:
        col_name (str): Column name to check
        
    Returns:
        bool: True if column should be left blank
    """
    return normalize_column_name(col_name) in BLANK_IDENTIFIER_COLUMNS


def extract_source_data_value(source_data, column_name):
    """
    Extract value from source data using column name.
    
    Args:
        source_data: Source data (pandas Series or dict-like)
        column_name (str): Column name to extract
        
    Returns:
        Any: Extracted value or empty string if not found
    """
    if hasattr(source_data, 'get'):
        return source_data.get(column_name, "")
    elif hasattr(source_data, 'index'):
        # Handle pandas Series
        for c in source_data.index:
            if str(c).strip() == column_name.strip():
                return source_data[c]
    return ""