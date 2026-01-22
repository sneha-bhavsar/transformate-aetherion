import pandas as pd
from common_lib.utils.logger import setup_logger
from utils.common.generate_mapping import generate_mappings
from utils.common.load_template_file import load_input_and_template_files
from utils.common.date_format import format_date_value
from config.config import (
    FBDI_SHEET_KEY_MAP, FBDI_SHEET_REFERENCE_KEY_MAP, GROUP_BY_EXCEPTIONS
)
 

def get_raw_id_key_for_sheet(sheet, mappings, module_name):
    fbdi_key = FBDI_SHEET_KEY_MAP.get(module_name).get(sheet)
    raw_id_key = mappings.get(sheet, {}).get(fbdi_key)
    logger = setup_logger(__name__)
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


def load_and_merge_input(input_file=None, file_group_id=None, mappings=None, module_name=None):
    xls_input = pd.ExcelFile(input_file.stream)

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

    logger = setup_logger(__name__)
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
                # filter common_cols to only those in raw_id_keys
                common_cols = [col for col in common_cols if col.split(".")[-1] in raw_id_keys]
                merge_key = common_cols[0].split(".")[-1] if common_cols else None
                if merge_key:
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

        merged_data.columns = [
            col.split(".")[-1] if ("." in col and col.split(".")[-1] in raw_id_keys) else col
            for col in merged_data.columns
        ]

    # ------------------- Combine unmerged sheets -------------------
    # Identify unmerged sheets (those not part of merge keys)
    unmerged_sheets = [
        sheet for sheet, df in input_file_data.items()
        if all(col.split(".")[-1] not in raw_id_keys for col in df.columns)
    ]

    unmerged_data_list = [input_file_data[sheet] for sheet in unmerged_sheets]

    if unmerged_data_list:
        # Concatenate unmerged sheets side by side
        unmerged_data = pd.concat(unmerged_data_list, axis=1)
        # Align row counts
        max_len = max(len(merged_data) if merged_data is not None else 0, len(unmerged_data))
        if merged_data is None:
            merged_data = pd.DataFrame(index=range(max_len))
        merged_data = merged_data.reindex(range(max_len))
        unmerged_data = unmerged_data.reindex(range(max_len))
        # Combine final DataFrame
        final_df = pd.concat([merged_data, unmerged_data], axis=1)
    else:
        final_df = merged_data

    return final_df
