import pandas as pd
import io
from .utils import (
    shift_all_columns_left, is_system_reference_col, is_source_system_col,
    is_blank_identifier_column, extract_source_data_value
)
from .data_processor import map_column_data
from config.config import (
    SHEETS_REQUIRING_SHIFT, DEFAULT_ACCOUNT_TYPE,
    DEFAULT_SOURCE_SYSTEM, DEFAULT_INSERT_UPDATE_FLAG,
    DEFAULT_SALES_TAX_INSIDE_CITY_LIMITS, FBDI_CSV_NAME_MAP
)
from utils.common.date_format import format_date_value
from common_lib.utils.logger import setup_logger

logger = setup_logger(__name__)


def create_fbdi_csv(sheet_name, hierarchy, mappings, output_columns, source_data_cache, batch_identifier):
    if sheet_name not in output_columns:
        logger.warning("Warning: %s not found in template, skipping...", sheet_name)
        return None

    logger.info("Processing sheet: %s", sheet_name)

    # Apply column shifting if needed
    original_template_cols = output_columns[sheet_name]
    if sheet_name in SHEETS_REQUIRING_SHIFT:
        shifted_template_cols = shift_all_columns_left(original_template_cols, sheet_name)
    else:
        shifted_template_cols = original_template_cols

    # Get column mappings and entity data
    column_map = mappings.get(sheet_name, {})
    entity_dict = _get_entity_dict_for_sheet(sheet_name, hierarchy)

    max_rows = len(entity_dict)
    if max_rows == 0:
        # return _create_empty_csv(sheet_name, shifted_template_cols)
        return None  # Skip empty sheets

    # Generate FBDI data
    entity_refs = list(entity_dict.keys())
    fbdi_data = []

    for row_idx in range(max_rows):
        row_data = _generate_row_data(
            row_idx, entity_refs, entity_dict, shifted_template_cols,
            column_map, hierarchy, source_data_cache, batch_identifier
        )
        fbdi_data.append(row_data)

    # Create and return in-memory CSV
    return _save_csv_file(sheet_name, fbdi_data, shifted_template_cols, max_rows)


def _get_entity_dict_for_sheet(sheet_name, hierarchy):
    """Get the appropriate entity dictionary based on sheet name."""
    if "PARTIES" in sheet_name:
        return hierarchy.parties
    elif "ACCOUNTS" in sheet_name and "SITE" not in sheet_name:
        return hierarchy.accounts
    elif "SITE" in sheet_name or "LOCATIONS" in sheet_name:
        return hierarchy.sites
    else:
        logger.info("No entity dictionary mapped for %s, skipping...", sheet_name)
        return {}


def _create_empty_csv(sheet_name, template_cols):
    """Create empty CSV for sheets with no data (in memory)."""
    logger.info("No data for %s, creating empty CSV...", sheet_name)
    empty_data = [[""] * len(template_cols)]
    df_out = pd.DataFrame(empty_data)

    buffer = io.BytesIO()
    df_out.to_csv(buffer, index=False, header=False)
    buffer.seek(0)

    csv_filename = f"{to_camel_case(sheet_name)}.csv"
    return csv_filename, buffer


def _generate_row_data(row_idx, entity_refs, entity_dict, template_cols,
                      column_map, hierarchy, source_data_cache, batch_identifier):
    """Generate data for a single row."""
    row_data = []
    entity_ref = entity_refs[row_idx] if row_idx < len(entity_refs) else ""
    entry = entity_dict.get(entity_ref, {})

    for col_idx, col in enumerate(template_cols):
        if col == "":
            row_data.append("")
            continue

        col_lower = col.lower()

        # Handle different column types
        if is_blank_identifier_column(col):
            row_data.append("")
        elif is_system_reference_col(col):
            value = _handle_system_reference_column(col, col_lower, entry, hierarchy, entity_ref)
            row_data.append(value)
        elif col == "Batch Identifier" or col == "*Batch Identifier":
            row_data.append(batch_identifier)
        elif col == "Account Type":
            row_data.append(DEFAULT_ACCOUNT_TYPE)
        elif is_source_system_col(col):
            row_data.append(DEFAULT_SOURCE_SYSTEM)
        elif col == "Sales Tax Inside City Limits":
            row_data.append(DEFAULT_SALES_TAX_INSIDE_CITY_LIMITS)
        elif col_lower in ["primary_flag", "acct_site_language", "party_site_language"]:
            row_data.append("")
        elif col_lower == "insert_update_flag":
            row_data.append(DEFAULT_INSERT_UPDATE_FLAG)
        else:
            value = _handle_mapped_column(col, column_map, entity_ref, entry, source_data_cache, batch_identifier)
            row_data.append(value)

    return row_data


def _handle_system_reference_column(col, col_lower, entry, hierarchy, entity_ref):
    """Handle system reference columns with proper OSR assignment."""
    if 'party site' in col_lower or ('party' in col_lower and 'site' in col_lower):
        return entry.get('site_osr') or entry.get('account_site_osr') or ""
    elif 'party original' in col_lower or (('party' in col_lower) and 'site' not in col_lower):
        if entity_ref in hierarchy.parties:
            return entity_ref
        else:
            return entry.get('party_osr') or ""
    elif 'account site purpose source system reference' in col_lower:
        purposes = entry.get('purposes', [])
        if purposes and len(purposes) > 0:
            return purposes[0].get('asp_osr', '')
        else:
            return ""
    elif 'account site' in col_lower or (('account' in col_lower) and 'site' in col_lower):
        return entry.get('account_site_osr') or ""
    elif 'customer account' in col_lower or ('account' in col_lower and 'site' not in col_lower):
        if entity_ref in hierarchy.accounts:
            return entity_ref
        else:
            return entry.get('account_osr') or ""
    elif 'location' in col_lower:
        return entry.get('location_osr') or ""
    elif 'purpose' in col_lower or 'site purpose' in col_lower:
        purposes = entry.get('purposes', [])
        if purposes and len(purposes) > 0:
            return purposes[0].get('purpose', '')
        else:
            return ""
    else:
        return entity_ref


def _handle_mapped_column(col, column_map, entity_ref, entry, source_data_cache, batch_identifier):
    """Handle columns that need mapping from source data."""
    entity_data = {entity_ref: entry}
    mapped_data = map_column_data(col, column_map, entity_data, 1, source_data_cache, batch_identifier)
    value = mapped_data[0] if mapped_data else ""

    if not value and 'data' in entry:
        source_data = entry['data']
        raw_val = extract_source_data_value(source_data, col)
        value = raw_val if raw_val is not None else ""

    return value


def _save_csv_file(sheet_name, fbdi_data, template_cols, max_rows):
    """Save FBDI data to in-memory CSV."""
    df_out = pd.DataFrame(fbdi_data)

    for col_idx in range(len(df_out.columns)):
        df_out.iloc[:, col_idx] = df_out.iloc[:, col_idx].apply(
            lambda x: format_date_value(x) if pd.notna(x) and x != "" else x
        )

    buffer = io.BytesIO()
    df_out.to_csv(buffer, index=False, header=False)
    buffer.seek(0)

    csv_filename = f"{to_camel_case(sheet_name)}.csv"
    logger.info("Prepared %s with %s records and %s columns", csv_filename, max_rows, len(template_cols))

    return csv_filename, buffer


def to_camel_case(sheet_name: str) -> str:
    return FBDI_CSV_NAME_MAP.get('CustomerImport').get(sheet_name, sheet_name)
