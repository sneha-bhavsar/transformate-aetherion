import pandas as pd
from config.config import (
    INPUT_FILE_HEADER_ROW, TEMPLATE_FILE_HEADER_ROW
)
from utils.common.storage import get_file
import requests
from io import BytesIO


def conversion_into_dict(file, head):
    sheets = file.sheet_names
    sheet_columns = {}
    
    for sheet in sheets:
        if sheet != "Instructions and CSV Generation":
            df = pd.read_excel(file, sheet_name=sheet, header=head)
            cols = [str(c).strip() for c in df.columns
                    if str(c).strip() and str(c).strip().lower() != "nan"]
            sheet_columns[sheet] = cols
        
    return sheet_columns


def download_fbdi_template(module_name: str) -> BytesIO:
    template_file_name = f"{module_name}Template.xlsm"
    url = f"https://www.oracle.com/webfolder/technetwork/docs/fbdi-25c/fbdi/xlsm/{template_file_name}"
    
    response = requests.get(url)
    if response.status_code != 200:
        raise ValueError(f"Failed to download template from {url} (status code: {response.status_code})")
    
    return BytesIO(response.content)


def load_input_and_template_files(input_file, file_group_id, module_name):
    if not input_file:
        input_file = get_file(file_group_id, "RAW_FILE.xlsx")
        if not input_file:
            raise ValueError("Failed to load input file from storage.")

    xls_input = pd.ExcelFile(input_file.stream)

    template_file_name = f"{module_name}Template.xlsm"

    xls_output = pd.ExcelFile(download_fbdi_template(module_name))

    # Extract column structures
    input_columns = conversion_into_dict(xls_input, head=INPUT_FILE_HEADER_ROW)
    output_columns = conversion_into_dict(xls_output, head=TEMPLATE_FILE_HEADER_ROW.get(module_name))

    if module_name == "AutoInvoiceImport":
        for sheet in output_columns:
            if output_columns[sheet]:
                output_columns[sheet] = output_columns[sheet][1:]

    return xls_input, input_columns, output_columns