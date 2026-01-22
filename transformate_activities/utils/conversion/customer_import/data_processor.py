"""
Data processing logic for FBDI Customer Data Migration

Contains:
- Customer hierarchy creation from source data
- Column mapping logic
- Data transformation functions
"""

from .osr_generator import CustomerHierarchy
from .utils import (
    get_party_key, get_account_key, get_site_key, get_location_key, get_site_purpose,
    classify_sheet_type, has_column_keywords, extract_source_data_value, get_site_use_id
)
from config.config import PARTY_SHEET_KEYWORDS, ACCOUNT_SHEET_KEYWORDS
from utils.common.date_format import format_date_value

def create_customer_hierarchy(source_data_cache, osr_gen, batch_identifier):
    """
    Build customer hierarchy from source data using OSR sequencing and reuse.
    
    Args:
        source_data_cache (dict): Dictionary of sheet_name -> DataFrame
        osr_gen (SequentialOSRGenerator): OSR generator instance
        
    Returns:
        CustomerHierarchy: Populated hierarchy with parties, accounts, and sites
    """
    hierarchy = CustomerHierarchy(osr_gen)
    
    # Lookup tables for reusing OSRs across sheets
    party_lookup = {}   # party_key -> party_osr
    account_lookup = {} # account_key -> account_osr

    for sheet_name, df in source_data_cache.items():
        sheet_type = classify_sheet_type(sheet_name)
        
        # Process different sheet types
        if sheet_type == 'party':
            _process_party_sheet(df, hierarchy, party_lookup)
        elif sheet_type == 'account':
            _process_account_sheet(df, hierarchy, party_lookup, account_lookup)
        elif sheet_type == 'site':
            _process_site_sheet(df, hierarchy, party_lookup, account_lookup)
        # else:
        #     # Fallback: generic scan of unknown sheets
        #     _process_unknown_sheet(df, hierarchy, party_lookup, account_lookup)

    return hierarchy


def _process_party_sheet(df, hierarchy, party_lookup):
    """Process party-like sheets."""
    for idx, row in df.iterrows():
        party_key = get_party_key(row)
        party_osr = party_lookup.get(party_key)
        
        if not party_osr:
            party_osr = hierarchy.add_party(row, party_key)
            if party_key:
                party_lookup[party_key] = party_osr


def _process_account_sheet(df, hierarchy, party_lookup, account_lookup):
    """Process account-like sheets."""
    for idx, row in df.iterrows():
        account_key = get_account_key(row)
        parent_party_key = get_party_key(row)
        
        # Ensure parent party exists
        parent_party_osr = party_lookup.get(parent_party_key)
        if not parent_party_osr:
            parent_party_osr = hierarchy.add_party(row, parent_party_key)
            if parent_party_key:
                party_lookup[parent_party_key] = parent_party_osr

        # Add or reuse account
        account_osr = account_lookup.get(account_key)
        if not account_osr:
            account_osr = hierarchy.add_account(row, parent_party_osr, account_key)
            if account_key:
                account_lookup[account_key] = account_osr


def _process_site_sheet(df, hierarchy, party_lookup, account_lookup):
    """Process site/address/location sheets."""
    for idx, row in df.iterrows():
        site_key = get_site_key(row)
        parent_account_key = get_account_key(row)
        parent_account_osr = account_lookup.get(parent_account_key)

        # Ensure parent account exists
        if not parent_account_osr:
            parent_party_key = get_party_key(row)
            parent_party_osr = party_lookup.get(parent_party_key)
            
            if not parent_party_osr:
                parent_party_osr = hierarchy.add_party(row, parent_party_key)
                if parent_party_key:
                    party_lookup[parent_party_key] = parent_party_osr
                    
            parent_account_osr = hierarchy.add_account(row, parent_party_osr, parent_account_key)
            if parent_account_key:
                account_lookup[parent_account_key] = parent_account_osr

        # Get additional site data
        location_key = get_location_key(row)
        site_purpose = get_site_purpose(row)
        site_use_id = get_site_use_id(row)
        purposes = [site_purpose] if site_purpose else []

        # Add site
        hierarchy.add_site(row, parent_account_osr, site_key, location_key, purposes,site_use_id)


def _process_unknown_sheet(df, hierarchy, party_lookup, account_lookup):
    """Process sheets with unknown classification by scanning column content."""
    for idx, row in df.iterrows():
        # Check if row contains party-related columns
        if has_column_keywords(row, PARTY_SHEET_KEYWORDS):
            party_key = get_party_key(row)
            party_osr = hierarchy.add_party(row, party_key)
            if party_key:
                party_lookup[party_key] = party_osr
                
        # Check if row contains account-related columns
        elif has_column_keywords(row, ACCOUNT_SHEET_KEYWORDS):
            account_key = get_account_key(row)
            parent_party_key = get_party_key(row)
            
            parent_party_osr = party_lookup.get(parent_party_key)
            if not parent_party_osr:
                parent_party_osr = hierarchy.add_party(row, parent_party_key)
                if parent_party_key:
                    party_lookup[parent_party_key] = parent_party_osr
                    
            account_osr = hierarchy.add_account(row, parent_party_osr, account_key)
            if account_key:
                account_lookup[account_key] = account_osr
        else:
            # Default: treat as party
            party_key = get_party_key(row) or f"default_{idx}"
            if party_key not in party_lookup:
                party_osr = hierarchy.add_party(row, party_key)
                party_lookup[party_key] = party_osr


def map_column_data(col, column_map, entity_data, max_rows, source_data_cache, batch_identifier):
    """
    Map column data from source to FBDI format based on mapping configuration.
    
    Args:
        col (str): Column name to map
        column_map (dict): Mapping configuration for the column
        entity_data (dict): Entity data dictionary
        max_rows (int): Maximum number of rows to generate
        source_data_cache (dict): Source data cache
        
    Returns:
        list: List of mapped values for the column
    """
    m = column_map.get(col)

    _batch_identifier = str(300000003651229)

    if isinstance(m, str) and m and m not in ["CSV", _batch_identifier]:
        return _handle_string_mapping(m, entity_data, max_rows, source_data_cache)
    elif isinstance(m, dict) and "sheet" in m and "column" in m:
        return _handle_dict_mapping(m, entity_data, max_rows, source_data_cache)
    elif isinstance(m, dict) and "value" in m:
        return _handle_value_mapping(m, max_rows)
    else:
        return [""] * max_rows


def _handle_string_mapping(mapping_str, entity_data, max_rows, source_data_cache):
    """Handle direct string mappings like 'Party.Party ID'."""
    # Handle mappings with sheet.column format
    if "." in mapping_str:
        sheet_name, column_name = mapping_str.split(".", 1)
    else:
        # Try to find the column in any sheet
        column_name = mapping_str
        sheet_name = None
        
    values = []
    for entity_ref, entity_info in entity_data.items():
        source_data = entity_info.get('data', {})
        value = ""
        
        # Try to get value from source_data (pandas Series)
        if hasattr(source_data, 'index'):
            for c in source_data.index:
                if str(c).strip() == column_name.strip():
                    value = source_data[c]
                    break
        
        # If still no value and we have a specific sheet, try source_data_cache
        if not value and sheet_name and sheet_name in source_data_cache:
            df = source_data_cache[sheet_name]
            if column_name in df.columns and len(df) > 0:
                value = df[column_name].iloc[0] if not df[column_name].empty else ""
        
        # If still no value, try to find the column in any sheet
        if not value and not sheet_name:
            for sheet, df in source_data_cache.items():
                if column_name in df.columns and len(df) > 0:
                    value = df[column_name].iloc[0] if not df[column_name].empty else ""
                    break
        
        formatted_value = format_date_value(value)
        values.append(formatted_value)
        
    return (values + [""] * max(0, max_rows - len(values)))[:max_rows]


def _handle_dict_mapping(mapping_dict, entity_data, max_rows, source_data_cache):
    """Handle dictionary mappings with explicit sheet and column."""
    sheet_name = mapping_dict["sheet"]
    column_name = mapping_dict["column"]
    values = []
    
    for entity_ref, entity_info in entity_data.items():
        source_data = entity_info.get('data', {})
        value = ""
        
        # Try to get value from source_data
        value = extract_source_data_value(source_data, column_name)
        
        # If still no value, try to get from source_data_cache
        if not value and sheet_name in source_data_cache:
            df = source_data_cache[sheet_name]
            if column_name in df.columns and len(df) > 0:
                value = df[column_name].iloc[0] if not df[column_name].empty else ""
        
        formatted_value = format_date_value(value)
        values.append(formatted_value)
        
    return (values + [""] * max(0, max_rows - len(values)))[:max_rows]


def _handle_value_mapping(mapping_dict, max_rows):
    """Handle static value mappings."""
    return [mapping_dict["value"]] * max_rows
