"""
Excel Reconciliation Report Generator
Auto-aligns columns between Input (merged sheets) and Oracle Report
"""

from io import BytesIO
import pandas as pd

from utils.common.storage import get_file, save_file
from utils.common.fetch_bip_report import fetch_uploaded_data
from werkzeug.datastructures import FileStorage

from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment
import json
from io import BytesIO
from werkzeug.datastructures import FileStorage
from common_lib.utils.logger import setup_logger

logger = setup_logger(__name__)

from utils.common.storage import get_file
from config.config import MAPPINGS_FILE_NAME

def extract_column_mapping(input_df, target_df, file_group_id=None, mappings=None):
    if mappings is None:
        mappings_file = get_file(file_group_id, MAPPINGS_FILE_NAME)
        if not mappings_file:
            logger.info("No mappings file found.")
            return {}
        try:
            mappings = json.load(mappings_file.stream)
        except Exception as e:
            logger.error("Error loading mappings JSON: %s", e)
            return {}

    column_mapping = {}

    # mappings may contain multiple sheets like RA_INTERFACE_LINES_ALL, RA_INTERFACE_DISTRIBUTIONS_ALL, etc.
    for sheet_name, sheet_mappings in mappings.items():
        for target_col, source_col in sheet_mappings.items():
            if not source_col:
                continue

            # Take only the part after last "." or ".*"
            cleaned_source = source_col

            # Check if this cleaned_source exists in input_df columns
            if cleaned_source in input_df.columns and target_col in target_df.columns:
                column_mapping[target_col] = cleaned_source
            else:
                # Debugging help
                logger = setup_logger(__name__)
                logger.warning("Could not match mapping: %s -> %s", target_col, cleaned_source)

    return column_mapping


def generate_recon_excel(input_df, target_df, file_group_id=None, mappings=None):
    # Extract column mapping first
    COLUMN_MAPPING = extract_column_mapping(input_df, target_df, file_group_id, mappings)

    # Build column pairs (Oracle col, Input col)
    col_pairs = []
    for oracle_col in target_df.columns:
        if oracle_col in input_df.columns:
            col_pairs.append((oracle_col, oracle_col))
        elif oracle_col in COLUMN_MAPPING and COLUMN_MAPPING[oracle_col] in input_df.columns:
            col_pairs.append((oracle_col, COLUMN_MAPPING[oracle_col]))
        else:
            logger = setup_logger(__name__)
            logger.info("Skipping Oracle col %s, no match found in input file.", oracle_col)

    # Sort both DataFrames by the columns that are actually compared (col_pairs)
    input_sort_cols = [input_col for _, input_col in col_pairs if input_col in input_df.columns]
    target_sort_cols = [oracle_col for oracle_col, _ in col_pairs if oracle_col in target_df.columns]

    if input_sort_cols:
        input_df = input_df.sort_values(
            by=input_sort_cols,
            key=lambda x: (
                x.apply(lambda col: col.map(lambda v: "" if pd.isna(v) else str(v)))
                if isinstance(x, pd.DataFrame)
                else x.map(lambda v: "" if pd.isna(v) else str(v))
            ),
        ).reset_index(drop=True)
    if target_sort_cols:
        target_df = target_df.sort_values(
            by=target_sort_cols,
            key=lambda x: (
                x.apply(lambda col: col.map(lambda v: "" if pd.isna(v) else str(v)))
                if isinstance(x, pd.DataFrame)
                else x.map(lambda v: "" if pd.isna(v) else str(v))
            ),
        ).reset_index(drop=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "Reconciliation Report"

    # Styles
    green_fill = PatternFill(start_color="90EE90", end_color="90EE90", fill_type="solid")
    red_fill = PatternFill(start_color="FFB6C1", end_color="FFB6C1", fill_type="solid")
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    center_align = Alignment(horizontal="center", vertical="center")

    COLUMN_MAPPING = extract_column_mapping(input_df, target_df, file_group_id, mappings)

    # Build column pairs (Oracle col, Input col)
    col_pairs = []
    for oracle_col in target_df.columns:
        if oracle_col in input_df.columns:
            col_pairs.append((oracle_col, oracle_col))
        elif oracle_col in COLUMN_MAPPING and COLUMN_MAPPING[oracle_col] in input_df.columns:
            col_pairs.append((oracle_col, COLUMN_MAPPING[oracle_col]))
        else:
            logger = setup_logger(__name__)
            logger.info("Skipping Oracle col %s, no match found in input file.", oracle_col)

    # ---- HEADERS ----
    col_idx = 1
    for oracle_col, input_col in col_pairs:
        ws.cell(1, col_idx, f"RAW:{input_col}").fill = header_fill
        ws.cell(1, col_idx).font = header_font
        col_idx += 1
    for oracle_col, input_col in col_pairs:
        ws.cell(1, col_idx, f"STATUS:{oracle_col}").fill = header_fill
        ws.cell(1, col_idx).font = header_font
        col_idx += 1
    for oracle_col, input_col in col_pairs:
        ws.cell(1, col_idx, f"UPLOADED:{oracle_col}").fill = header_fill
        ws.cell(1, col_idx).font = header_font
        col_idx += 1

    # ---- ROWS ----
    row_num = 2
    input_len = len(input_df)
    target_len = len(target_df)
    max_len = max(input_len, target_len)
    for i in range(max_len):
        col_idx = 1
        raw_vals = []
        for oracle_col, input_col in col_pairs:
            raw_val = str(input_df[input_col].iloc[i]) if i < input_len and input_col in input_df.columns else ""
            ws.cell(row_num, col_idx, raw_val)
            raw_vals.append(raw_val)
            col_idx += 1
        uploaded_vals = []
        for oracle_col, input_col in col_pairs:
            uploaded_val = str(target_df[oracle_col].iloc[i]) if i < target_len and oracle_col in target_df.columns else ""
            raw_val = raw_vals[col_pairs.index((oracle_col, input_col))]
            is_match = (raw_val.strip().lower() == uploaded_val.strip().lower()) if raw_val and uploaded_val else False
            status_cell = ws.cell(row_num, col_idx, "True" if is_match else "False")
            status_cell.fill = green_fill if is_match else red_fill
            status_cell.alignment = center_align
            uploaded_vals.append(uploaded_val)
            col_idx += 1
        for uploaded_val in uploaded_vals:
            ws.cell(row_num, col_idx, uploaded_val)
            col_idx += 1
        row_num += 1

    # Auto column widths
    for col_cells in ws.columns:
        max_length = max(len(str(cell.value)) if cell.value else 0 for cell in col_cells)
        ws.column_dimensions[col_cells[0].column_letter].width = min(max_length + 2, 50)

    output_file_buffer = BytesIO()
    wb.save(output_file_buffer)
    output_file_buffer.seek(0)

    return FileStorage(stream=output_file_buffer, filename="Reconciliation_Report.xlsx")

def generate_reconciliation_report(recon_report_params, input_file, module_name=None, file_group_id=None, mappings=None, fusion_config=None):
    logger = setup_logger(__name__)
    logger.info("Starting reconciliation...")

    if not input_file:
        input_file = get_file(file_group_id, "RAW_FILE.xlsx")

    input_df = None
    if module_name == "CustomerImport": 
        from utils.conversion.customer_import.load_input_data_for_recon import load_and_merge_input
        input_df = load_and_merge_input(input_file)
    else:
        from utils.common.load_input_data_for_recon import load_and_merge_input
        input_df = load_and_merge_input(input_file=input_file, file_group_id=file_group_id, mappings=mappings, module_name=module_name)

    target_df = fetch_uploaded_data(recon_report_params, module_name, fusion_config=fusion_config)

    logger.info("TARGET DF preview: %s", target_df.head())

    if target_df is None or len(target_df) == 0:
        logger.info("No uploaded data found!")
        return None 

    recon_report = generate_recon_excel(input_df, target_df, file_group_id, mappings)

    # Get the raw bytes once
    report_bytes = recon_report.stream.getvalue()

    # Save to storage
    save_file(FileStorage(stream=BytesIO(report_bytes), filename=recon_report.filename), file_group_id, "Reconciliation_Report.xlsx")

    return recon_report  # safe to return, stream is still usable in memory


if __name__ == "__main__":
    module_name = "CustomerImport"
    # module_name = "POPurchaseOrderImport"
    # module_name = "AutoInvoiceImport"
    with open(f"tests/input/{module_name}_RAW_FILE.xlsx", "rb") as f:
        input_file = FileStorage(stream=BytesIO(f.read()), filename=f"tests/input/{module_name}_RAW_FILE.xlsx")
    mappings = None
    with open(f"tests/input/{module_name}_test_mapping.json", "r", encoding="utf-8") as mf:
        mappings = json.load(mf)
        
    fusion_config={
        "base_url": "https://fa-eqje-dev7-saasfademo1.ds-fa.oraclepdemos.com",
        "username": "Harsh.Itkar",
        "password": "Welcome@123"
    }

    # recon_report_params = [str(8684432)]
    recon_report_params = [str(20047624493142)]

    recon_report = generate_reconciliation_report(
        recon_report_params,
        input_file,
        module_name=module_name,
        file_group_id=1759513532,
        mappings=mappings,
        fusion_config=fusion_config
    )
    
    with open("tests/output/recon_test.xlsx", "wb") as out_f:
        out_f.write(recon_report.stream.getvalue())
    
    if recon_report:
        logger.info("Reconciliation report generated successfully!")
    else:
        logger.info("Reconciliation failed: no report generated.")
 