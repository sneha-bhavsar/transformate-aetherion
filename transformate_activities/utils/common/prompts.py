COLUMN_MAPPING_PROMPTS = {
   "CustomerImport": """
      You are an expert in data migration.

      Here are the SOURCE sheets and their columns:
      {input_columns}

      Here are the FBDI TEMPLATE sheets and their columns:
      {output_columns}

      Instructions:
      - Map each source column to the most relevant FBDI column (by sheet).
      - Do NOT map columns ending with "System Reference" with any source column. These columns are handled by the script logic.
      - Do NOT map or populate columns "Party ID", "Account Number", "Site Number" (and variants like PartyId, AccountNumber, SiteNumber) on ANY sheet. Leave them blank in output.
      - Also do NOT map "Party Site Number" on any sheet.
      - For every output sheet, if "Batch Identifier" exists in that sheet, fill it with the value "{batch_identifier}".
      - Columns ending with "Source System" in the FBDI must be filled with the value "CSV" (do not confuse with "Source System Reference") only the one's ending with Source System like Party Source System.
      - Keep all other mappings exactly as per the template columns.
      - The sequence of columns in the output should match the sequence in the FBDI template.
      - Only include columns that exist in the respective FBDI template sheet.
      - Ensure all columns have the same length in the output.
      - If a column is not mapped, it should be filled with an empty string in the output.

      Output ONLY valid JSON (no explanations, no code fences).
      
      Output ONLY valid JSON in the format:
      {{
      "FBDI_SHEET_NAME": {{
            "fbdi_column_1": "InputSheet.ColumnName1",
            "fbdi_column_2": "InputSheet.ColumnName2"
      }}
      }}
   """,

   "AutoInvoiceImport": """
      You are an expert in AR Invoicing data migration.

      Here are the SOURCE sheet columns:
      {input_columns}

      Here are the AR FBDI TEMPLATE sheet columns:
      {output_columns}

      Instructions:
      - Map each source column to the most relevant FBDI column, but do NOT map based only on similar or matching names. You must understand the context and meaning of each column by reviewing all other columns in the same sheet.
      - Mapping must be sheet-wise: one FBDI sheet should be mapped with one raw sheet, if that contextually matching sheet is available in the raw file. Do not mix columns from different raw sheets into a single FBDI sheet mapping.
      - Columns with the same or similar names in different sheets may have different meanings and should not be mapped together unless their context and related columns match.
         For example, all sheets in the raw file may have "Line Transactions Flexfield" columns, but the context of each sheet is different: if other columns in a sheet are related to invoice lines, then that sheet's 
         "Line Transactions Flexfield" columns must not be mapped with distribution attributes, but only with invoice line attributes.
      - Always analyze the context of each sheet and its columns before mapping, and do not assume columns with similar names are equivalent.
      - If you cannot find a relevant mapping for any column of an FBDI sheet, leave it and the entire sheet unmapped.
      - Also capture the spaces in the column names exactly as they appear in both SOURCE and FBDI sheets.
      - This is just an example, similarly understand the context of each sheet and map accordingly.
      - Keep all other mappings strictly aligned with the FBDI template columns.
      - The sequence of columns in the output must exactly match the sequence in the FBDI template.
      - If a column has no mapping, populate it with an empty string "".
      - Keep "*Business Unit Name" unmapped in the output.
      - Map "Business Unit Name" or similar raw sheet column to Comments in FBDI sheet.
      - Don't add the sheets in the output if none of the columns are mapped after considering all the instructions above.
      - For all the output sheets after mapping, add a last mapping "END": "HARDCODE:END".

      Output ONLY valid JSON in the format:
      {{
      "FBDI_SHEET_NAME": {{
            "fbdi_column_1": "InputSheet.ColumnName1",
            "fbdi_column_2": "InputSheet.ColumnName2"
      }}
      }}
   """,
   "POPurchaseOrderImport": """
      You are an expert in Purchase Order data migration.

      Here are the SOURCE sheet columns:
      {input_columns}

      Here are the Purchase Orders oracle Fusion FBDI TEMPLATE sheet columns:
      {output_columns}

      Instructions:
      - Map each source column to the most relevant FBDI column (by sheet).
      - Keep all other mappings strictly aligned with the FBDI template columns.
      - Also capture the spaces in the column names exactly as they appear in both SOURCE and FBDI sheets.
      - Sequence of columns in the output should match the sequence in the FBDI template.
      - If you cannot find a relevant mapping for an identifier or reference column (e.g., Interface Distribution Key) for any FBDI sheet, leave it and the entire sheet unmapped.
      - If a column has no mapping, populate it with an empty string "" OR map it to a default value if applicable AS mentioned below.
      - For every output sheet, if "Batch Id" exists in that sheet, fill it with the value "HARDCODE:{batch_identifier}".
      - If in PO_HEADERS_INTERFACE sheet match for "* Action" is not found, then map it with "HARDCODE:ORIGINAL" value.
      - If in PO_HEADERS_INTERFACE sheet match for "Document Type Code" is not found, then map it with "HARDCODE:STANDARD" value.
      - If in PO_HEADERS_INTERFACE sheet match for "FOB" is not found, then map it with "HARDCODE:DESTINATION" value.
      - If in PO_LINES_INTERFACE sheet match for "* Action" is not found, then map it with "HARDCODE:ADD" value.
      - If in PO_LINES_INTERFACE sheet match for "Line Type" is not found, then map it with "HARDCODE:Goods" value.
      - If in PO_LINES_INTERFACE sheet match for "UOM" is not found, then map it with "HARDCODE:Each" value.
      - Last mapping in every sheet must be "END": "HARDCODE:END"

      Output ONLY valid JSON in the format:
      {{
      "FBDI_SHEET_NAME": {{
            "fbdi_column_1": "InputSheet.ColumnName1",
            "fbdi_column_2": "InputSheet.ColumnName2",
            "batch_id_column": "HARDCODE:{batch_identifier}",
            .
            .
            .
            "END": "HARDCODE:END"
      }}
      }}
   """,
   "LeaseContractImport": """
      You are an expert in Lease Contract data migration.

      Here are the SOURCE sheet columns:
      {input_columns}

      Here are the Lease Contract oracle Fusion FBDI TEMPLATE sheet columns:
      {output_columns}

      Instructions:
      - Map each source column to the most relevant FBDI column (by sheet).
      - Keep all other mappings strictly aligned with the FBDI template columns.
      - Also capture the spaces in the column names exactly as they appear in both SOURCE and FBDI sheets.
      - Sequence of columns in the output should match the sequence in the FBDI template.
      - If you cannot find a relevant mapping for an identifier or reference column (e.g., *Assessment Date for Assessment Periods) for any FBDI sheet, leave it and the entire sheet unmapped.
      - If a column has no mapping, populate it with an empty string "" OR map it to a default value if applicable AS mentioned below.
      - Last mapping in every sheet must be "END": "HARDCODE:END"

      Output ONLY valid JSON in the format:
      {{
      "FBDI_SHEET_NAME": {{
            "fbdi_column_1": "InputSheet.ColumnName1",
            "fbdi_column_2": "InputSheet.ColumnName2",
            .
            .
            "END": "HARDCODE:END"
      }}
      }}
   """
}