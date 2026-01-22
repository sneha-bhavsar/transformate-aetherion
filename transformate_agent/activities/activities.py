from temporalio import activity

@activity.defn(name = "validate_input_activity")
async def validate_input_activity(fusion_config: dict, module_name: str, import_params: dict) -> dict:
    pass

@activity.defn(name = "read_file_activity")
async def read_file_activity(input_file_key: str) -> dict:
    pass

@activity.defn(name = "data_migration_activity")
async def data_migration_activity(file_group_id: int, module_name: str) -> dict:
    pass


@activity.defn(name = "upload_to_ucm_activity")
async def upload_to_ucm_activity(file_group_id: int, fusion_config: dict) -> dict:
    pass


@activity.defn(name = "run_ilc_activity")
async def run_ilc_activity(doc_id: str, file_group_id: int, module_name: str, fusion_config: dict) -> dict:
    pass


@activity.defn(name = "poll_job_status_activity")
async def poll_job_status_activity(reqst_id: str, fusion_config: dict) -> dict:
    pass


@activity.defn(name = "run_bulk_import_job_activity")
async def run_bulk_import_job_activity(import_params: dict, module_name: str, fusion_config: dict, batch_identifier: str | None = None) -> dict:
    pass


@activity.defn(name = "generate_recon_report_activity")
async def generate_recon_report_activity(params: list, file_group_id: int, module_name: str, fusion_config: dict) -> dict:
    pass
