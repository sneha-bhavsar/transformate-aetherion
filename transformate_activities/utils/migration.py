import sys
import time
import json
from werkzeug.datastructures import FileStorage
from datetime import datetime

from utils.common.oracle_integration_api import (
    upload_file_to_ucm,
    interface_loader_controller,
    run_import_job,
    get_ess_job_status,
)
from utils.common.storage import (
    get_file, save_file, move_file_to_file_group, delete_file_group_from_s3
)
from utils.common.file_operations import (
    base64_to_filestorage, create_zip_package, file_to_base64
)
from config.config import (
    MAPPINGS_FILE_NAME, IMPORT_PROCESS_MAP, run_migration, get_params, 
    REQUIRES_BATCH_ID, FBDI_PACKAGE_NAME_PREFIX
)
from utils.common.reconciliation_report import generate_reconciliation_report
from utils.common.batch_id_generate import generate_batch_id
from utils.common.fusion_rest import test_credentials
from common_lib.utils.logger import setup_logger


def data_migration(file_group_id, batch_identifier=None, module_name=None):
    input_file_base64 = file_to_base64(get_file(file_group_id, "RAW_FILE.xlsx"))
    if not input_file_base64:
        return None, None, {"error": "Could not retrieve uploaded file"}
    input_file = base64_to_filestorage(input_file_base64, "RAW_FILE.xlsx")
    csv_files = []
    mappings = None
    mappings, csv_files = run_migration(module_name, input_file, file_group_id, batch_identifier)

    if not csv_files:
        return None, None, {"error": "Could not generate CSV files for ZIP"}
    zip_package = create_zip_package(csv_files)
    save_file(zip_package, file_group_id, fr"{FBDI_PACKAGE_NAME_PREFIX}_{file_group_id}.zip")

    zip_package.seek(0)
    return mappings, zip_package, None


def upload_to_ucm(file_group_id=None, fusion_config=None):
    zip_package = get_file(file_group_id, fr"{FBDI_PACKAGE_NAME_PREFIX}_{file_group_id}.zip")
    if not zip_package:
        return None, {"error": "Could not retrieve ZIP package"}
    doc_id = upload_file_to_ucm(zip_package, file_group_id, fusion_config)
    if not doc_id:
        return None, {"error": "Upload to UCM failed"}
    return doc_id, None


def run_ilc(doc_id, file_group_id=None, module_name=None, fusion_config=None):
    import_process = IMPORT_PROCESS_MAP.get(module_name)
    ilc_params = {
        "import_process": import_process,
        "document_id": doc_id,
        "fbdi_package_name": f"{FBDI_PACKAGE_NAME_PREFIX}_{file_group_id}.zip",
    }
    reqst_id_ilc = interface_loader_controller(ilc_params, fusion_config=fusion_config)
    if not reqst_id_ilc:
        return None, {"error": "ESS Job submission failed (ILC)"}
    return reqst_id_ilc, None


def poll_job_status(reqst_id, poll_interval=30, max_attempts=30, job_name="Job", fusion_config=None):
    logger = setup_logger(__name__)
    logger.info("Checking %s status...", job_name)
    status = None
    for attempt in range(max_attempts):
        time.sleep(poll_interval)
        status_obj = get_ess_job_status(reqst_id, fusion_config=fusion_config)
        if isinstance(status_obj, dict):
            status = status_obj["JOBS"]["STATUS"]
        else:
            status = status_obj
        logger.info("%s Status [attempt %s]: %s", job_name, attempt+1, status)
        if status in ("SUCCEEDED", "ERROR", "FAILED"):
            break
    return status

 
def run_bulk_import_job(import_params, module_name, batch_identifier=None, fusion_config=None):
    logger = setup_logger(__name__)
    logger.info("Running bulk_import Bulk Import with params: %s", import_params)
    bulk_import_reqst_id = run_import_job(import_params, module_name, fusion_config=fusion_config)
    if not bulk_import_reqst_id:
        return None, {"error": "bulk_import Bulk Import Job submission failed"}
    return bulk_import_reqst_id, None


def generate_recon_report(params, file_group_id=None, module_name=None, fusion_config=None):
    input_file = get_file(file_group_id, "RAW_FILE.xlsx")
    if not input_file:
        logger = setup_logger(__name__)
        logger.info("Could not retrieve uploaded file for reconciliation report")
        return None
    mappings = get_file(file_group_id, MAPPINGS_FILE_NAME)
    if not mappings:
        return None
    mappings = json.load(mappings.stream)
    try:
        logger = setup_logger(__name__)
        logger.info("Generating reconciliation report...")
        recon_report = generate_reconciliation_report(
            params,
            input_file,
            module_name,
            file_group_id,
            mappings=mappings,
            fusion_config=fusion_config
        )
        logger.info("Reconciliation report generated: %s", recon_report)
        return recon_report
    except Exception as e:
        logger = setup_logger(__name__)
        logger.error("Failed to generate reconciliation report: %s", e)
        return None