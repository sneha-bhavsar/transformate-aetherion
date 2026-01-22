import asyncio
import json
import os
from datetime import timedelta
from temporalio import workflow
from temporalio.common import RetryPolicy
from typing import Dict, Any
from dotenv import load_dotenv

load_dotenv()

instance_username = os.getenv("USERNAME")
instance_password = os.getenv("PASSWORD")


@workflow.defn(name="Transformate")
class ConversionWorkflow:
    """Temporal workflow for FBDI conversion process - PURE LOGIC ONLY"""

    @workflow.run
    async def run(self, payload: Dict[str, Any]) -> dict:
        logger = workflow.logger

        input_file_key = payload.get("input_file_key")
        module_name = payload.get("module_name")
        base_url = payload.get("base_url")
        param1 = payload.get("import_param1")
        param2 = payload.get("import_param2")
        username = instance_username
        password = instance_password
        fusion_config = {
            "base_url": base_url,
            "username": username,
            "password": password,
        }

        if module_name == "AutoInvoiceImport":
            import_params = {"business_unit": param1, "batch_source": param2}
        elif module_name == "POPurchaseOrderImport":
            import_params = {"business_unit": param1, "buyer_name": param2}
        else:
            import_params = {}

        activity_task_queues = payload.get("activity_task_queues")

        logger.info("Workflow started with payload: %s", payload)

        # Normalize uploaded_files -> input_file_key if not explicitly provided
        if not input_file_key:
            uploaded_files = payload.get("uploaded_files")
            if isinstance(uploaded_files, list) and len(uploaded_files) > 0:
                input_file_key = uploaded_files[0]

        # Helper to robustly parse JSON objects that might be provided as strings
        def _parse_json_object(value, key_hint: str | None = None) -> dict:
            if isinstance(value, dict):
                return value
            if isinstance(value, str):
                text = value.strip()
                # If user pasted with key label, e.g., "fusion_config": { ... }
                if key_hint and f'"{key_hint}"' in text:
                    # take substring after first ':'
                    colon_index = text.find(":")
                    if colon_index != -1:
                        text = text[colon_index + 1 :].strip()
                # Trim to the outermost {...}
                if not (text.startswith("{") and text.endswith("}")):
                    start = text.find("{")
                    end = text.rfind("}")
                    if start != -1 and end != -1 and end > start:
                        text = text[start : end + 1]
                try:
                    return json.loads(text)
                except Exception:
                    return {}
            return {}

        # Normalize configs to dicts if they arrived as strings
        fusion_config = _parse_json_object(fusion_config, key_hint="fusion_config")
        import_params = _parse_json_object(import_params, key_hint="import_params")

        if (
            "base_url" not in fusion_config.keys()
            or "username" not in fusion_config.keys()
            or "password" not in fusion_config.keys()
        ):
            return {
                "error": "Fusion config must include base_url, username, and password",
                "success": False,
            }

        if not input_file_key:
            return {
                "error": "Valid input_file_key is required",
                "success": False,
            }

        # PURE LOGIC: Set default values and validate inputs
        if import_params is None:
            import_params = {}

        # PURE LOGIC: Configure retry policy
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=1),
            maximum_interval=timedelta(seconds=30),
            maximum_attempts=3,
        )

        # PURE LOGIC: Determine workflow parameters
        poll_interval = 30
        max_attempts = 30

        validate_input_result = await workflow.execute_activity(
            "validate_input_activity",
            task_queue=activity_task_queues["validate_input_activity"],
            args=[fusion_config, module_name, import_params],
            schedule_to_close_timeout=timedelta(minutes=10),
            retry_policy=retry_policy,
        )
        if not validate_input_result.get("success"):
            return

        import_params = validate_input_result.get("import_params")

        logger.info("Import parameters after validation: %s", import_params)

        try:
            read_file_activity_result = await workflow.execute_activity(
                "read_file_activity",
                task_queue=activity_task_queues["read_file_activity"],
                args=[input_file_key],
                schedule_to_close_timeout=timedelta(minutes=10),
                retry_policy=retry_policy,
            )

            file_group_id = read_file_activity_result.get("file_group_id")

            logger.info("file_group_id: %s", file_group_id)

            # STEP 3: Data migration (ACTIVITY CALL)
            migration_result = await workflow.execute_activity(
                "data_migration_activity",
                task_queue=activity_task_queues["data_migration_activity"],
                args=[file_group_id, module_name],
                schedule_to_close_timeout=timedelta(minutes=30),
                retry_policy=retry_policy,
            )

            # PURE LOGIC: Check migration result
            if "error" in migration_result:
                return migration_result

            batch_identifier = migration_result["batch_identifier"]

            # STEP 5: Upload to UCM (ACTIVITY CALL)
            ucm_result = await workflow.execute_activity(
                "upload_to_ucm_activity",
                task_queue=activity_task_queues["upload_to_ucm_activity"],
                args=[file_group_id, fusion_config],
                schedule_to_close_timeout=timedelta(minutes=15),
                retry_policy=retry_policy,
            )

            # PURE LOGIC: Check UCM result
            if "error" in ucm_result:
                return ucm_result
            doc_id = ucm_result.get("doc_id")

            # STEP 6: Run ILC (ACTIVITY CALL)
            ilc_result = await workflow.execute_activity(
                "run_ilc_activity",
                task_queue=activity_task_queues["run_ilc_activity"],
                args=[doc_id, file_group_id, module_name, fusion_config],
                schedule_to_close_timeout=timedelta(minutes=10),
                retry_policy=retry_policy,
            )

            # PURE LOGIC: Check ILC result
            if "error" in ilc_result:
                return ilc_result
            reqst_id_ilc = ilc_result.get("reqst_id")

            # STEP 7: Poll ILC job status with heartbeat (PURE LOGIC + ACTIVITY CALLS)
            ilc_status = await self._poll_job(
                reqst_id_ilc,
                poll_interval,
                max_attempts,
                fusion_config,
                retry_policy,
                activity_task_queues,
            )

            # PURE LOGIC: Check ILC status
            if ilc_status != "SUCCEEDED":
                return {
                    "interface_loader": {
                        "reqst_id": reqst_id_ilc,
                        "status": ilc_status,
                    },
                    "error": "Interface Loader did not succeed. Skipping Bulk Import.",
                }

            # STEP 8: Run bulk import job (ACTIVITY CALL)
            bulk_import_result = await workflow.execute_activity(
                "run_bulk_import_job_activity",
                task_queue=activity_task_queues["run_bulk_import_job_activity"],
                args=[import_params, module_name, batch_identifier, fusion_config],
                schedule_to_close_timeout=timedelta(minutes=90),
                retry_policy=retry_policy,
            )

            # PURE LOGIC: Check bulk import result
            if "error" in bulk_import_result:
                return bulk_import_result
            bulk_import_reqst_id = bulk_import_result.get("reqst_id")

            # STEP 9: Poll bulk import job status with heartbeat (PURE LOGIC + ACTIVITY CALLS)
            bulk_import_status = await self._poll_job(
                bulk_import_reqst_id,
                poll_interval,
                max_attempts,
                fusion_config,
                retry_policy,
                activity_task_queues,
            )

            # STEP 10: Generate reconciliation report if bulk import succeeded (ACTIVITY CALL)
            recon_result = None
            if bulk_import_status == "SUCCEEDED":
                # Ensure batch_identifier and bulk_import_reqst_id are int or None
                batch_id_arg = (
                    int(batch_identifier)
                    if batch_identifier is not None
                    and not isinstance(batch_identifier, int)
                    and str(batch_identifier).isdigit()
                    else batch_identifier
                )
                bulk_import_reqst_id_arg = (
                    int(bulk_import_reqst_id)
                    if bulk_import_reqst_id is not None
                    and not isinstance(bulk_import_reqst_id, int)
                    and str(bulk_import_reqst_id).isdigit()
                    else bulk_import_reqst_id
                )
                recon_result = await workflow.execute_activity(
                    "generate_recon_report_activity",
                    task_queue=activity_task_queues["generate_recon_report_activity"],
                    args=[
                        file_group_id,
                        module_name,
                        fusion_config,
                        batch_id_arg,
                        bulk_import_reqst_id_arg,
                    ],
                    schedule_to_close_timeout=timedelta(minutes=20),
                    retry_policy=retry_policy,
                )

            final_response = {
                "success": True,
                "interface_loader": {
                    "reqst_id": reqst_id_ilc,
                    "status": ilc_status,
                },
                "bulk_import": {
                    "reqst_id": bulk_import_reqst_id,
                    "status": bulk_import_status,
                },
                "reconciliation_report_flag": True
                if recon_result.get("success")
                else False,
                "reconciliation_report_message": recon_result.get("message")
                or recon_result.get("error"),
            }

            # if recon_result.get('success'):
            #     final_response["output_file_key"] = f"{file_group_id}/Reconciliation_Report.xlsx"

            # return final_response

            # Alternative Backend Payload (Recommended for Clean Definition List View)

            final_response_data = {
                # Clean up keys for display in the frontend definition list
                "Success Status": final_response.get("success"),
                "Interface Loader Request ID": final_response.get(
                    "interface_loader", {}
                ).get("reqst_id"),
                "Interface Loader Status": final_response.get(
                    "interface_loader", {}
                ).get("status"),
                "Bulk Import Request ID": final_response.get("bulk_import", {}).get(
                    "reqst_id"
                ),
                "Bulk Import Status": final_response.get("bulk_import", {}).get(
                    "status"
                ),
                "Reconciliation Report Flag": final_response.get(
                    "reconciliation_report_flag"
                ),
                "Reconciliation Report Message": final_response.get(
                    "reconciliation_report_message"
                ),
            }

            # --- Handle the Conditional Reconciliation Report Download Link ---
            # The logic to check for 'success' still applies
            if recon_result.get("success"):
                file_key = f"{file_group_id}/Reconciliation_Report.xlsx"

                # Build the S3 download object (The required structure for AutoRenderer)
                download_object = {
                    "type": "s3_download_link",
                    "title": "Reconciliation Report",
                    "file_key": file_key,
                    "label": "Download XLSX",
                    "extension": "xlsx",
                }

                # Embed the download object directly into the main dictionary
                final_response_data["Reconciliation Report Download"] = download_object

            # --- Final Return Value ---
            # Return the dictionary (object) directly.
            return final_response_data

        except Exception as e:
            # PURE LOGIC: Handle exceptions deterministically
            return {
                "error": f"Workflow execution failed: {str(e)}",
                "module_name": module_name,
                "success": False,
            }

    async def _poll_job(
        self,
        reqst_id: str,
        poll_interval: int,
        max_attempts: int,
        fusion_config: dict,
        retry_policy: RetryPolicy,
        activity_task_queues: dict,
    ) -> str:
        """Poll job status deterministically inside workflow"""
        for attempt in range(max_attempts):
            # ACTIVITY CALL: Poll job status (side effect)
            status_result = await workflow.execute_activity(
                "poll_job_status_activity",
                task_queue=activity_task_queues["poll_job_status_activity"],
                args=[reqst_id, fusion_config],
                schedule_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )

            status = status_result.get("status", "UNKNOWN")
            if status in ["SUCCEEDED", "ERROR", "FAILED"]:
                return status

            # Deterministic sleep
            await asyncio.sleep(poll_interval)

        return "TIMEOUT"
