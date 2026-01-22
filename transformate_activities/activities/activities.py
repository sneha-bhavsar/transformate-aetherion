from temporalio import activity

@activity.defn
async def validate_input_activity(fusion_config: dict, module_name: str, import_params: dict) -> dict:
    """Activity to validate Fusion configuration"""
    from utils.migration import test_credentials, REQUIRES_BATCH_ID, get_params
        
    test_credentials_result = test_credentials(fusion_config)

    if "error" in test_credentials_result:
        return test_credentials_result

    if module_name not in REQUIRES_BATCH_ID.keys():
        return {
            "success": False,
            "error": f"Invalid module name: {module_name}",
        }

    get_params_result = get_params(import_params, fusion_config, module_name)
    if "error" in get_params_result:
        return get_params_result    

    activity.heartbeat("Fusion configuration validated")
    return {
        "success": True,
        "import_params": get_params_result
    }

@activity.defn
async def read_file_activity(input_file_key) -> dict:
    """Activity to read a file from storage"""
    from utils.migration import move_file_to_file_group, time
    
    file_group_id = int(time.time())
    input_file = move_file_to_file_group(input_file_key, file_group_id)
    if not input_file:
        return {
            "success": False,
            "error": "Failed to move file to file group"
        }

    activity.heartbeat("File read successfully")
    return {
        "file_group_id": file_group_id
    }

@activity.defn
async def data_migration_activity(file_group_id: int, module_name: str) -> dict:
    """Activity to perform data migration and create FBDI packages"""
    activity.heartbeat("Starting data migration activity")

    from utils.migration import data_migration, file_to_base64, generate_batch_id, REQUIRES_BATCH_ID

    batch_identifier = generate_batch_id() if REQUIRES_BATCH_ID.get(module_name) else None

    _, zip_package, error = data_migration(file_group_id, batch_identifier, module_name)
    
    if error:
        return {"error": str(error), "success": False}

    if not zip_package:
        return {"error": "No package generated", "success": False}

    activity.heartbeat()
    return {
        "status": "success",
        "filename": zip_package.filename,
        "batch_identifier": batch_identifier
    } 


@activity.defn
async def upload_to_ucm_activity(file_group_id: int, fusion_config: dict) -> dict:
    """Activity to upload ZIP package to UCM"""
    activity.heartbeat()

    from utils.migration import base64_to_filestorage, upload_to_ucm

    doc_id, error = upload_to_ucm(file_group_id, fusion_config)
    if error:
        return error

    activity.heartbeat()
    return {
        "success": True,
        "doc_id": doc_id
    }


@activity.defn
async def run_ilc_activity(doc_id: str, file_group_id: int, module_name: str, fusion_config: dict) -> dict:
    """Activity to run Interface Loader Controller"""
    activity.heartbeat()

    from utils.migration import base64_to_filestorage, run_ilc

    reqst_id_ilc, error = run_ilc(doc_id, file_group_id, module_name, fusion_config)
    if error:
        return error

    activity.heartbeat()
    return {
        "reqst_id": reqst_id_ilc, 
        "success": True
    }


@activity.defn
async def poll_job_status_activity(reqst_id: str, fusion_config: dict) -> dict:
    """Activity to poll job status with heartbeat"""
    activity.heartbeat()

    from utils.migration import poll_job_status

    status = poll_job_status(reqst_id, fusion_config=fusion_config)
    activity.heartbeat()
    return {
        "status": status, 
        "reqst_id": reqst_id
    }


@activity.defn
async def run_bulk_import_job_activity(import_params: dict, module_name: str, batch_identifier: str = None, fusion_config: dict = None) -> dict:
    """Activity to run bulk import job"""
    activity.heartbeat()

    from utils.migration import run_bulk_import_job, REQUIRES_BATCH_ID
    
    if REQUIRES_BATCH_ID.get(module_name):
        import_params["interface_batch_id"] = batch_identifier

    bulk_import_reqst_id, error = run_bulk_import_job(import_params, module_name, batch_identifier, fusion_config=fusion_config)
    if error:
        return error

    activity.heartbeat()
    return {
        "success": True,
        "reqst_id": bulk_import_reqst_id,
    }


@activity.defn
async def generate_recon_report_activity(file_group_id: int, module_name: str, fusion_config: dict, batch_identifier: int=None, bulk_import_reqst_id: int=None) -> dict:
    """Activity to generate reconciliation report"""
    activity.heartbeat()

    from utils.migration import generate_recon_report, file_to_base64, REQUIRES_BATCH_ID

    if REQUIRES_BATCH_ID.get(module_name):
        recon_params = [batch_identifier]
    else:
        recon_params = [bulk_import_reqst_id]

    recon_report = generate_recon_report(recon_params, file_group_id, module_name, fusion_config)

    if recon_report is None:
        return {
            "success": False,
            "error": "Failed to generate reconciliation report"
        }

    activity.heartbeat()
    return {
        "success": True
    }
    