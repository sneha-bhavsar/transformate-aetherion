from datetime import datetime
import pandas as pd

from utils.common.generate_mapping import generate_mappings
from utils.common.load_template_file import load_input_and_template_files
from utils.common.date_format import format_date_value
from io import BytesIO, StringIO
from werkzeug.datastructures import FileStorage
from config.config import (
    FBDI_CSV_NAME_MAP, FBDI_SHEET_KEY_MAP, FBDI_SHEET_REFERENCE_KEY_MAP, GROUP_BY_EXCEPTIONS
)
from utils.common.batch_id_generate import generate_batch_id
from common_lib.utils.logger import setup_logger

logger = setup_logger(__name__)

def get_raw_id_key_for_sheet(sheet, mappings, module_name):
    fbdi_key = FBDI_SHEET_KEY_MAP.get(module_name).get(sheet)
    raw_id_key = mappings.get(sheet, {}).get(fbdi_key)
    logger.info("get_raw_id_key_for_sheet: sheet=%s, fbdi_key=%s, result=%s", sheet, fbdi_key, raw_id_key)
    return raw_id_key

def split_raw_sheet_key(raw_sheet_key):
    if "." not in raw_sheet_key:
        return None, raw_sheet_key

    raw_id_key_split = raw_sheet_key.split(".") if raw_sheet_key else None

    raw_id_key_sheet = raw_id_key_split[0] if raw_id_key_split and len(raw_id_key_split) > 1 else None
    raw_id_key_name = raw_id_key_split[1] if raw_id_key_split and len(raw_id_key_split) > 1 else None

    return raw_id_key_sheet, raw_id_key_name


def get_common_columns(df1, df2):
    """
    Return a list of columns that are common between df1 and df2
    based only on the suffix (after the last dot).
    """
    df1_suffix_map = {col.split(".")[-1]: col for col in df1.columns}
    df2_suffix_map = {col.split(".")[-1]: col for col in df2.columns}

    common_suffixes = set(df1_suffix_map.keys()).intersection(df2_suffix_map.keys())

    return [df1_suffix_map[suffix] for suffix in common_suffixes]


def get_output_data_for_fbdi(input_file=None, file_group_id=None, batch_identifier=None, module_name=None):
    # Load input and template files
    xls_input, input_columns, output_columns = load_input_and_template_files(
        input_file, file_group_id, module_name
    )

    logger.info("Input Columns keys: %s", list(input_columns.keys()))
    logger.info("Output Columns keys: %s", list(output_columns.keys()))

    # Generate mappings
    mappings = generate_mappings(input_columns, output_columns, batch_identifier, module_name=module_name, file_group_id=file_group_id)
    logger.info("Mappings keys: %s", list(mappings.keys()))
    logger.info("Output Columns keys: %s", list(output_columns.keys()))

    # Get all sheet names from input file
    sheets = pd.ExcelFile(xls_input).sheet_names
    if "Instructions and CSV Generation" in sheets:
        sheets.remove("Instructions and CSV Generation")

    # Read input file sheets into DataFrames
    input_file_data = {}
    for sheet in sheets:
        input_file_data[sheet] = pd.read_excel(xls_input, sheet_name=sheet, header=None)
        input_file_data[sheet].columns = input_file_data[sheet].iloc[0]
        input_file_data[sheet] = input_file_data[sheet].iloc[1:].reset_index(drop=True)

    # Build raw_id_keys for joining sheets
    raw_id_keys = []
    for fbdi_sheet, sheet_mapping in mappings.items():
        raw_id_key = get_raw_id_key_for_sheet(fbdi_sheet, mappings, module_name)
        if raw_id_key:
            _, raw_id_key_name = split_raw_sheet_key(raw_id_key)
            if raw_id_key_name and raw_id_key_name not in raw_id_keys:
                raw_id_keys.append(raw_id_key_name)

    logger.info("Raw ID keys for joining sheets: %s", raw_id_keys)

    # Prefix each sheet's columns with sheet name to avoid collisions
    for sheet in sheets:
        if sheet in input_file_data:
            df = input_file_data[sheet]
            df = df.add_prefix(f"{sheet}.")
            input_file_data[sheet] = df
            
    merged_data = None
    if len(raw_id_keys) > 0:
        # Merge all sheets based on raw_id_key_name
        for sheet in input_file_data.keys():
            if merged_data is None:
                merged_data = input_file_data[sheet]
            else:
                common_cols = get_common_columns(merged_data, input_file_data[sheet])
                logger.info("Merging on common columns between merged data and sheet %s: %s", sheet, common_cols)
                # filter common_cols to only those in raw_id_keys
                common_cols = [col for col in common_cols if col.split(".")[-1] in raw_id_keys]
                merge_key = common_cols[0].split(".")[-1] if common_cols else None
                if merge_key:
                    logger.info("Using merge key: %s", merge_key)
                    # remove the prefix of key in merged_df and input_file_data[sheet] where suffix matches merge_key
                    merged_data.columns = [
                        col.split(".")[-1] if col.split(".")[-1] == merge_key else col
                        for col in merged_data.columns
                    ]
                    input_file_data[sheet].columns = [
                        col.split(".")[-1] if col.split(".")[-1] == merge_key else col
                        for col in input_file_data[sheet].columns
                    ]
                    merged_data = pd.merge(merged_data, input_file_data[sheet], on=merge_key, how="outer")
                else:
                    logger.info("No common columns found between merged data and sheet %s. Skipping merge.", sheet)

        merged_data.columns = [
            col.split(".")[-1] if ("." in col and col.split(".")[-1] in raw_id_keys) else col
            for col in merged_data.columns
        ]


    output_data = {}
    
    for fbdi_sheet, sheet_mapping in mappings.items():
        if fbdi_sheet not in output_columns:
            logger.info("Skipping unknown output sheet: %s", fbdi_sheet)
            continue

        if FBDI_SHEET_KEY_MAP.get(module_name).get(fbdi_sheet):
            output_cols = output_columns[fbdi_sheet]
            selected_cols = []
            for out_col, in_col in sheet_mapping.items():
                if out_col in output_cols and in_col in merged_data.columns:
                    selected_cols.append(in_col)

            logger.info("Selected columns for sheet %s: %s", fbdi_sheet, selected_cols)

            if not selected_cols:
                logger.info("No valid columns to map for sheet %s. Skipping.", fbdi_sheet)
                continue

            _, identifier_key = split_raw_sheet_key(get_raw_id_key_for_sheet(fbdi_sheet, mappings, module_name))

            logger.info("Identifier key for sheet %s: %s", fbdi_sheet, identifier_key)

            selected_cols.append(identifier_key)

            if identifier_key not in merged_data.columns:
                logger.info("Identifier key %s not found in merged data for sheet %s. Skipping.", identifier_key, fbdi_sheet)
                continue

            if FBDI_SHEET_REFERENCE_KEY_MAP.get(module_name).get(fbdi_sheet):
                reference_value = FBDI_SHEET_REFERENCE_KEY_MAP.get(module_name).get(fbdi_sheet)
                reference_key_sheet = None
                for k, v in FBDI_SHEET_KEY_MAP.get(module_name).items():
                    if v == reference_value:
                        reference_key_sheet = k
                        break
                _, reference_key = split_raw_sheet_key(get_raw_id_key_for_sheet(reference_key_sheet, mappings, module_name))
                logger.info("Reference key for sheet %s: %s", fbdi_sheet, reference_key)
                selected_cols.append(reference_key)
                sheet_mapping[FBDI_SHEET_REFERENCE_KEY_MAP.get(module_name).get(fbdi_sheet)] = sheet_mapping.get(FBDI_SHEET_REFERENCE_KEY_MAP.get(module_name).get(fbdi_sheet)).split(".")[-1]
            
            # Handle group by exceptions if present in config
            group_by_exceptions = GROUP_BY_EXCEPTIONS.get(module_name, {}).get(fbdi_sheet)
            if group_by_exceptions:
                # Use the exception columns for groupby instead of just identifier_key
                groupby_cols = [col.split(".")[-1] for col in group_by_exceptions if col]
                logger.info("Using group by exception columns for sheet %s: %s", fbdi_sheet, groupby_cols)
                temp_df = merged_data[selected_cols].groupby(groupby_cols).first().reset_index()
            else:
                temp_df = merged_data[selected_cols].groupby(identifier_key).first().reset_index() 
                
            sheet_mapping[FBDI_SHEET_KEY_MAP.get(module_name).get(fbdi_sheet)] = sheet_mapping.get(FBDI_SHEET_KEY_MAP.get(module_name).get(fbdi_sheet)).split(".")[-1]
        
        else:
            logger.info("Processing sheet without raw ID key: %s", fbdi_sheet)
            temp_df = None
            for val in sheet_mapping.values():
                if val != "" and "." in val:
                    sheet_name = val.split(".")[0]
                    break
            if sheet_name and sheet_name in input_file_data:
                temp_df = input_file_data[sheet_name]
            else:
                raise ValueError("Could not determine sheet name for processing sheet without raw ID key.")
        
        logger.info("Temp DataFrame columns for sheet %s: %s", fbdi_sheet, (temp_df.columns.tolist() if temp_df is not None else 'N/A'))
        
        df_output = pd.DataFrame(columns=output_columns[fbdi_sheet])
            
        # migrate the data from temp_df to df_output based on mapping
        for out_col, in_col in sheet_mapping.items():
            logger.info("Mapping output column '%s' from input column '%s'", out_col, in_col)
            if in_col in temp_df.columns:
                df_output[out_col] = temp_df[in_col]
            if "HARDCODE:" in in_col:
                hardcoded_value = in_col.split("HARDCODE:")[-1]
                df_output[out_col] = hardcoded_value
            if 'date' in out_col.lower():
                df_output[out_col] = df_output[out_col].apply(format_date_value)

        output_data[fbdi_sheet] = df_output

    return output_data, mappings


def migrate_data_for_fbdi(input_file=None, file_group_id=None, batch_identifier=None, module_name=None):
    output_data, mappings = get_output_data_for_fbdi(input_file, file_group_id, batch_identifier, module_name=module_name)
    csv_files = []
    for sheet_name, df in output_data.items():
        csv_buffer = StringIO()
        df.to_csv(csv_buffer, index=False, header=False)
        csv_buffer.seek(0)
        csv_files.append((f"{FBDI_CSV_NAME_MAP.get(module_name).get(sheet_name)}.csv", csv_buffer))
    return (mappings, csv_files)