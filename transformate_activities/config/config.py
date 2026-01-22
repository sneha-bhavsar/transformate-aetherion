from datetime import datetime
import importlib


INSTANCE_URL_SUFFIX = "/fscmRestApi/resources/11.13.18.05/erpintegrations"
        
GEMINI_LLM_CONFIG = {
    "num_keys": 6,
    "max_requests_per_min": 10,
    "current_index": 0,
    "max_tokens": 2000
}

# --- File Names ---
MAPPINGS_FILE_NAME = "mappings.json"
OSR_MAPS_FILE_NAME = "osr_maps.json"

REQUIRES_BATCH_ID = {
    "CustomerImport": True,
    "POPurchaseOrderImport": True,
    "AutoInvoiceImport": False,
    "LeaseContractImport": False
}

INPUT_FILE_HEADER_ROW = 0
TEMPLATE_FILE_HEADER_ROW = {
    "CustomerImport": 3,
    "AutoInvoiceImport": 3,
    "POPurchaseOrderImport": 3,
    "LeaseContractImport": 2
}

# has to be non None for reading data from merged sheet
# if None, data will be read from individual sheets
FBDI_SHEET_KEY_MAP = {
    "AutoInvoiceImport": {
        "RA_INTERFACE_LINES_ALL": None,
        "RA_INTERFACE_DISTRIBUTIONS_ALL": None,
        "RA_INTERFACE_SALESCREDITS_ALL": None,
        "AR_INTERFACE_CONTS_ALL": None,
    },
    "CustomerImport": {
        "HZ_IMP_PARTIES_T": "* Party ID",
        "HZ_IMP_PARTYSITES_T": "* Party Site ID",
        "HZ_IMP_PARTYSITEUSES_T": "* Party Site Use ID",
        "HZ_IMP_ACCOUNTS_T": "* Account ID",
        "HZ_IMP_ACCTSITES_T": "* Account Site ID",
        "HZ_IMP_ACCTSITEUSES_T": "* Account Site Use ID",
        "HZ_IMP_ACCOUNTRELS": "* Account Relationship ID",
        "HZ_IMP_ACCTCONTACTS_T": "* Account Contact ID",
        "HZ_IMP_CONTACTPTS_T": "* Contact Point ID",
        "HZ_IMP_CONTACTROLES": "* Contact Role ID",
        "HZ_IMP_CONTACTS_T": "* Contact ID",
        "HZ_IMP_LOCATIONS_T": "* Location ID",
        "HZ_IMP_RELSHIPS_T": "* Relationship ID",
        "HZ_IMP_ROLERESP": "* Role Responsibility ID",
        "HZ_IMP_CLASSIFICS_T": "* Classification Code",
        "HZ_IMP_PERSONLANG": "* Person Language ID",
        "RA_CUSTOMER_PROFILES_INT_ALL": "* Customer Profile ID",
        "RA_CUST_PAY_METHOD_INT_ALL": "* Customer Payment Method ID",
        "RA_CUSTOMER_BANKS_INT_ALL": "* Customer Bank Account ID"
    },
    "POPurchaseOrderImport": {    
        "PO_DISTRIBUTIONS_INTERFACE": "Interface Distribution Key",
        "PO_LINE_LOCATIONS_INTERFACE": "* Interface Line Location Key",
        "PO_LINES_INTERFACE": "* Interface Line Key",
        "PO_HEADERS_INTERFACE": "* Interface Header Key"
    },
    "LeaseContractImport": {    
        "Leases": "*Interface Lease ID",
        "Assets": "*Interface Asset ID",
        "Asset Serials": "*Serial Number",
        "Payments": "*Interface Payment ID",
        "Payment Lines": "Interface Line Number",
        "Options": "*Interface Option ID",
        "Option Lines": "Interface Line Number",
        "Payment Increase Agreements": "*Interface Agreement ID",
        "Assessment Periods": "*Assessment Date",
        "Rights": "*Interface Right ID",
        "Obligations": "*Interface Obligation ID",
        "Milestones": "*Interface Milestone ID",
        "Payment or Option Accounts": "*Interface Payment ID / Interface Option ID"
    }
}

GROUP_BY_EXCEPTIONS = {
    "LeaseContractImport": {
        "Assessment Periods": ["*Interface Agreement ID", "*Assessment Date"]
    }
}

FBDI_SHEET_REFERENCE_KEY_MAP = {
    "AutoInvoiceImport": {
        "RA_INTERFACE_LINES_ALL": None,
        "RA_INTERFACE_DISTRIBUTIONS_ALL": None,
        "RA_INTERFACE_SALESCREDITS_ALL": None,
        "AR_INTERFACE_CONTS_ALL": None,
    },
    "POPurchaseOrderImport": {
        "PO_HEADERS_INTERFACE": None,
        "PO_LINES_INTERFACE": "* Interface Header Key",
        "PO_LINE_LOCATIONS_INTERFACE": "* Interface Line Key",
        "PO_DISTRIBUTIONS_INTERFACE": "* Interface Line Location Key"
    },
    "LeaseContractImport": {
        "Leases": None,
        "Assets": "*Interface Lease ID",
        "Asset Serials": "*Interface Asset ID",
        "Payments": "*Interface Lease ID",
        "Payment Lines": "*Interface Payment ID",
        "Options": "*Interface Lease ID",
        "Option Lines": "*Interface Option ID",
        "Payment Increase Agreements": "*Interface Lease ID",
        "Assessment Periods": "*Interface Agreement ID",
        "Rights": "*Interface Lease ID",
        "Obligations": "*Interface Lease ID",
        "Milestones": "*Interface Lease ID",
        "Payment or Option Accounts": "*Interface Lease ID"
    }
}

MIGRATIONS = {
    "CustomerImport": (
        "utils.conversion.customer_import.data_migration",
        "migrate_customers_data_for_fbdi",
    ),
    "default": (
        "utils.common.data_migration",
        "migrate_data_for_fbdi",
    ),
}

def run_migration(module_name, input_file, file_group_id, batch_identifier=None):
    module_path, func_name = MIGRATIONS.get(module_name, MIGRATIONS["default"])
    func = getattr(importlib.import_module(module_path), func_name)
    return func(input_file, file_group_id, batch_identifier, module_name)

FBDI_CSV_NAME_MAP = {
    "CustomerImport": {
        "HZ_IMP_PARTIES_T": "HzImpPartiesT",
        "HZ_IMP_PARTYSITES_T": "HzImpPartySitesT",
        "HZ_IMP_PARTYSITEUSES_T": "HzImpPartySiteUsesT",
        "HZ_IMP_ACCOUNTS_T": "HzImpAccountsT",
        "HZ_IMP_ACCTSITES_T": "HzImpAcctSitesT",
        "HZ_IMP_ACCTSITEUSES_T": "HzImpAcctSiteUsesT",
        "HZ_IMP_ACCOUNTRELS": "HzImpAccountRels",
        "HZ_IMP_ACCTCONTACTS_T": "HzImpAcctContactsT",
        "HZ_IMP_CONTACTPTS_T": "HzImpContactPtsT",
        "HZ_IMP_CONTACTROLES": "HzImpContactRoles",
        "HZ_IMP_CONTACTS_T": "HzImpContactsT",
        "HZ_IMP_LOCATIONS_T": "HzImpLocationsT",
        "HZ_IMP_RELSHIPS_T": "HzImpRelshipsT",
        "HZ_IMP_ROLERESP": "HzImpRoleResp",
        "HZ_IMP_CLASSIFICS_T": "HzImpClassificsT",
        "HZ_IMP_PERSONLANG": "HzImpPersonLang",
        "RA_CUSTOMER_PROFILES_INT_ALL": "RaCustomerProfilesIntAll",
        "RA_CUST_PAY_METHOD_INT_ALL": "RaCustPayMethodIntAll",
        "RA_CUSTOMER_BANKS_INT_ALL": "RaCustomerBanksIntAll"
    },
    "POPurchaseOrderImport": {
        "PO_HEADERS_INTERFACE": "PoHeadersInterfaceOrder",
        "PO_LINES_INTERFACE": "PoLinesInterfaceOrder",
        "PO_LINE_LOCATIONS_INTERFACE": "PoLineLocationsInterfaceOrder",
        "PO_DISTRIBUTIONS_INTERFACE": "PoDistributionsInterfaceOrder"
    },
    "AutoInvoiceImport": {
        "RA_INTERFACE_LINES_ALL": "RaInterfaceLinesAll",
        "RA_INTERFACE_DISTRIBUTIONS_ALL": "RaInterfaceDistributionsAll",
        "RA_INTERFACE_SALESCREDITS_ALL": "RaInterfaceSalesCreditsAll",
        "AR_INTERFACE_CONTS_ALL": "ArInterfaceContsAll",
    },
    "LeaseContractImport": {
        "Payment or Option Accounts": "FlaAccountsInt",
        "Assessment Periods": "FlaAgreementPeriodsInt",
        "Payment Increase Agreements": "FlaAgreementsInt",
        "Asset Serials": "FlaAssetSerialsInt",
        "Assets": "FlaAssetsInt",
        "Leases": "FlaLeasesInt",
        "Milestones": "FlaMilestonesInt",
        "Obligations": "FlaObligationsInt",
        "Options": "FlaOptionHeadersInt",
        "Option Lines": "FlaOptionLinesInt",
        "Payments": "FlaPaymentHeadersInt",
        "Payment Lines": "FlaPaymentLinesInt",
         
    }
}

# --- Job and ESS Parameter Templates ---
ILC_ESSParameters_TEMPLATE = "{import_process},{document_id},N,N,{fbdi_package_name}"

IMPORT_JOB_PAYLOAD = {
    "CustomerImport": {
        "JobPackageName": "oracle/apps/ess/cdm/foundation/bulkImport",
        "JobDefName": "CDMAutoBulkImportJob",
        "ESSParameters": "{interface_batch_id},{interface_batch_id},CUSTOMER,CSV"
    },
    "AutoInvoiceImport": {
        "JobPackageName": "/oracle/apps/ess/financials/receivables/transactions/autoInvoices/",
        "JobDefName": "AutoInvoiceImportEss",
        "ESSParameters": "{business_unit},{batch_source},{gl_date},,,,,,,,,,,,,,,,,,,,Y,N"
    },
    "POPurchaseOrderImport": {
        "JobPackageName": "/oracle/apps/ess/prc/po/pdoi/",
        "JobDefName": "ImportSPOJob",
        "ESSParameters": "{business_unit_id},{buyer_id},BYPASS,{business_unit_id},{interface_batch_id},N,,N,{business_unit_id}_{interface_batch_id}"
    },
    "LeaseContractImport": {
        "JobPackageName": "",
        "JobDefName": "",
        "ESSParameters": ""
    }
}

IMPORT_PROCESS_MAP = {
    "CustomerImport": 4,
    "AutoInvoiceImport": 2,
    "POPurchaseOrderImport": 21,
}

# Don't add batch identifier for these modules. It will be added after generated as "interface_batch_id"
def get_params(import_params=None, fusion_config=None, module_name=None) -> dict:
    params = {}
    if module_name == "AutoInvoiceImport":
        from utils.common.fusion_rest import get_business_unit_id
        params = {
            "business_unit": get_business_unit_id(import_params.get("business_unit"), fusion_config=fusion_config),
            "batch_source": import_params.get("batch_source"),
            "gl_date": import_params.get("gl_date") if import_params.get("gl_date") else datetime.now().strftime("%Y-%m-%d")
        }
    elif module_name == "POPurchaseOrderImport":
        from utils.common.fusion_rest import get_business_unit_id, get_buyer_id
        params = {
            "business_unit_id": get_business_unit_id(import_params.get("business_unit"), fusion_config=fusion_config),
            "buyer_id": get_buyer_id(import_params.get("buyer_name"), fusion_config=fusion_config),
        }
    return params

WSDL_URL_SUFFIX = "/xmlpserver/services/v2/ReportService?wsdl"

TARGET_REPORT_PATH = {
    "CustomerImport": "/Custom/Migration Reports/Report/CUSTOMER_RECON_REPORT.xdo",
    "AutoInvoiceImport": "/Custom/Migration Reports/Report/AR_INVOICE_RECON_REPORT.xdo",
    "POPurchaseOrderImport": "/Custom/Migration Reports/Report/PO_RECON_REPORT.xdo",
    "LeaseContractImport": "/Custom/Migration Reports/Report/LEASE_CONTRACT_RECON_REPORT.xdo"
}


RECON_REPORT_PARAMS = {
    "CustomerImport": "BATCH_ID",
    "POPurchaseOrderImport": "BATCH_ID",
    "AutoInvoiceImport": "REQUEST_ID",
    "LeaseContractImport": "REQUEST_ID"
}


FBDI_PACKAGE_NAME_PREFIX = "FBDI_Package"

RECON_REPORT_COLUMNS_MAP = {
    "CustomerImport": {
        "BATCH_ID": "BATCH ID",
        "ACCOUNT_NAME": "Account Description",
        "ADDRESS_LINE1": "Address Line 1",
        "CUSTOMER_PROFILE_CLASS": "Customer profile class",
        "SITE_PURPOSE": "*Purpose",
        "SITE_NUMBER": "Site",
    },
    "AutoInvoiceImport": {
        "REQUEST_ID": "Request ID",
        "ACCOUNT_NUMBER": "Bill-to Customer Account Number",
        "INVOICE_NUMBER": "Invoice Number",
        "TRANSACTION_LINE_AMOUNT": "Transaction Line Amount",
        "INTERFACE_LINE_ATTRIBUTE3": "Line Transactions Flexfield Segment 3",
    },
    "POPurchaseOrderImport": {
        "BATCH_ID": "Batch ID",
        "BU_NAME": "Procurement BU",
        "LINE_NUM": "Line",
        "SHIPMENT_NUM": "Schedule",
        "DISTRIBUTION_NUM": "Distribution",
        "QUANTITY": "Quantity",
        "AMOUNT": "Price",
        "NOTE_TO_VENDOR": "Note to Supplier",
        "ITEM_NUMBER": "Item",
        "SEGMENT1": "Order"
    },
    "LeaseContractImport": {
        "REQUEST_ID": "Request ID",
        "LEASE_NUMBER": "Lease Number",
        "ASSET_NUMBER": "Asset Number",
        "PAYMENT_NUMBER": "Payment Number",
        "OPTION_NUMBER": "Option Number",
        "AGREEMENT_NUMBER": "Agreement Number",
        "RIGHT_NUMBER": "Right Number",
        "OBLIGATION_NUMBER": "Obligation Number",
        "MILESTONE_NUMBER": "Milestone Number",
    },
}

# --- Key Lists ---
SITE_USE_ID_KEYS = ['site_use_id', 'Site Use ID', 'site use id', 'use_id', 'Site Use Type', 'site_use_type', 'purpose', 'site purpose']


OSR_PADDING = 4


CURRENT_TIMESTAMP = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
OSR_BASE_PREFIXES = {
    "P": fr"P{CURRENT_TIMESTAMP}",
    "PS": fr"PS{CURRENT_TIMESTAMP}",
    "A": fr"A{CURRENT_TIMESTAMP}",
    "AS": fr"AS{CURRENT_TIMESTAMP}",
    "L": fr"L{CURRENT_TIMESTAMP}",
    "ASP": fr"ASP{CURRENT_TIMESTAMP}"
}

DEFAULT_ACCOUNT_TYPE = "R"
DEFAULT_SOURCE_SYSTEM = "CSV"
DEFAULT_INSERT_UPDATE_FLAG = "I"
DEFAULT_SALES_TAX_INSIDE_CITY_LIMITS = "0"


EXCLUDED_COLUMNS = [
    'account number',
    'party site number'
]


SHEETS_REQUIRING_SHIFT = ["HZ_IMP_ACCTSITES_T", "HZ_IMP_ACCTSITEUSES_T"]


SKIP_SHEETS = ["instructions and csv generation"]


PARTY_KEYS = ['customer_id', 'party_id', 'customer_number', 'id']
ACCOUNT_KEYS = ['account_id', 'account_number', 'id']
SITE_KEYS = ['site_id', 'address_id', 'location_id', 'id']
LOCATION_KEYS = ['location_id', 'location_number', 'id']
SITE_PURPOSE_KEYS = ['Site Purpose', 'site_purpose', 'site purpose', 'purpose']
SITE_USE_TYPE_KEYS = ['Site Use Type', 'site_use_type', 'site use type', 'use_type']


PARTY_SHEET_KEYWORDS = ['party', 'customer', 'organization']
ACCOUNT_SHEET_KEYWORDS = ['account']
SITE_SHEET_KEYWORDS = ['site', 'address', 'location']


BLANK_IDENTIFIER_COLUMNS = {
    "party id", "partyid",
    "account number", "accountnumber",
    "site number", "sitenumber",
    "party site number", "partysitenumber"
}



DATE_FORMATS = [
    '%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%m/%d/%Y',
    '%m/%d/%y', '%d/%m/%Y', '%d/%m/%y', '%Y/%m/%d',
    '%d-%m-%Y', '%d-%m-%y'
]

OUTPUT_DATE_FORMAT = '%Y/%m/%d'