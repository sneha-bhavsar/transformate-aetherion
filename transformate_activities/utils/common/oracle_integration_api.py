import json
import requests
from requests.auth import HTTPBasicAuth
from common_lib.utils.logger import setup_logger
from config.config import (
    INSTANCE_URL_SUFFIX,
    ILC_ESSParameters_TEMPLATE,
    IMPORT_JOB_PAYLOAD,
    FBDI_PACKAGE_NAME_PREFIX,
)
from utils.common.file_operations import file_to_base64
from utils.common.storage import get_file


def _post_request(payload, fusion_config=None):
    """Send a POST request to UCM with given payload and return response."""
    headers = {"Content-Type": "application/json"}
    response = requests.post(
        f"{fusion_config.get('base_url')}{INSTANCE_URL_SUFFIX}",
        headers=headers,
        auth=HTTPBasicAuth(
            fusion_config.get("username"), fusion_config.get("password")
        ),
        data=json.dumps(payload),
    )
    return response


def _handle_response(response, success_key=None, error_msg="Request failed"):
    """Handle standard UCM response, return extracted key or None."""
    logger = setup_logger(__name__)
    logger.info("Response status code: %s", response.status_code)

    if response.status_code == 201:
        return response.json().get(success_key) if success_key else response.json()
    else:
        logger.error("%s: %s", error_msg, response.text)
        return None


# ------------------------------
# Upload File To UCM
# ------------------------------


def upload_file_to_ucm(zip_package=None, file_group_id=None, fusion_config=None):
    if not zip_package:
        zip_package = get_file(
            file_group_id, rf"{FBDI_PACKAGE_NAME_PREFIX}_{file_group_id}.zip"
        )
        if not zip_package:
            raise ValueError("No ZIP package provided or found in storage.")

    logger = setup_logger(__name__)
    logger.info("Uploading file to UCM...")

    b64_content = file_to_base64(zip_package)
    payload = {
        "OperationName": "uploadFileToUCM",
        "DocumentContent": b64_content,
        "DocumentAccount": "fin$/receivables$/import$",
        "ContentType": "application/zip",
        "FileName": (
            zip_package.filename
            if hasattr(zip_package, "filename")
            else f"{FBDI_PACKAGE_NAME_PREFIX}_{file_group_id}.zip"
        ),
    }

    response = _post_request(payload, fusion_config=fusion_config)
    return _handle_response(
        response, success_key="DocumentId", error_msg="Upload failed"
    )


# ------------------------------
# Interface Loader Controller
# ------------------------------


def interface_loader_controller(ilc_params, fusion_config=None):
    ess_params = ILC_ESSParameters_TEMPLATE.format(**ilc_params)
    logger = setup_logger(__name__)
    logger.info("Running ILC job with parameters: %s", ess_params)

    payload = {
        "OperationName": "submitESSJobRequest",
        "JobPackageName": "oracle/apps/ess/financials/commonModules/shared/common/interfaceLoader",
        "JobDefName": "InterfaceLoaderController",
        "ESSParameters": ess_params,
    }

    response = _post_request(payload, fusion_config=fusion_config)
    return _handle_response(
        response, success_key="ReqstId", error_msg="ILC submission failed"
    )


# ------------------------------
# Run Import Job
# ------------------------------


def run_import_job(params, module_name, fusion_config=None):
    logger = setup_logger(__name__)
    import_payload = IMPORT_JOB_PAYLOAD.get(module_name)
    ess_parameters = import_payload.get("ESSParameters").format(**params)

    logger = setup_logger(__name__)
    logger.info(
        "Running %s import job with parameters: %s",
        module_name,
        ess_parameters,
    )

    payload = {
        "OperationName": "submitESSJobRequest",
        "JobPackageName": import_payload["JobPackageName"],
        "JobDefName": import_payload["JobDefName"],
        "ESSParameters": ess_parameters,
    }

    logger = setup_logger(__name__)
    logger.info("Import Job Payload: %s", payload)

    response = _post_request(payload, fusion_config=fusion_config)
    return _handle_response(
        response, success_key="ReqstId", error_msg=f"{module_name} import failed"
    )


# ------------------------------
# Get ESS Job Status
# ------------------------------


def get_ess_job_status(reqst_id, fusion_config=None):
    payload = {
        "OperationName": "getESSJobStatus",
        "ReqstId": str(reqst_id),
    }

    response = _post_request(payload, fusion_config=fusion_config)

    if response.status_code == 201:
        raw_status = response.json().get("RequestStatus")
        try:
            return json.loads(raw_status)
        except Exception:
            return raw_status
    else:
        logger = setup_logger(__name__)
        logger.error("Error getting status: %s", response.text)
        return None
