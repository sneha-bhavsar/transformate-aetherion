import os
from io import BytesIO
from werkzeug.datastructures import FileStorage
from dotenv import load_dotenv
from botocore.exceptions import ClientError

from common_lib.storage.storage_client import storage as ursa_storage
from common_lib.utils.logger import setup_logger

load_dotenv()

logger = setup_logger(__name__)

# Initialize Ursa storage client (S3-compatible)
if not ursa_storage.client:
    try:
        ursa_storage.init_client()
    except Exception as e:
        logger.error(f"Failed to initialize Ursa storage client: {e}")
        raise

S3_BUCKET = os.getenv("TENANT_ID", "demo")

def save_file(file: FileStorage, file_group_id: int, filename: str = None) -> FileStorage:
    if not filename:
        filename = file.filename
    file.stream.seek(0)
    file_bytes = file.stream.read()
    s3_key = f"{file_group_id}/{filename}"
    client = ursa_storage.client
    if client is None:
        ursa_storage.init_client()
        client = ursa_storage.client
    try:
        client.upload_fileobj(
            Fileobj=BytesIO(file_bytes),
            Bucket=S3_BUCKET,
            Key=s3_key,
            ExtraArgs={"ContentType": file.content_type or "application/octet-stream"},
        )
    except ClientError as e:
        logger = setup_logger(__name__)
        logger.error("Upload to S3 failed: %s", e)
        raise
    return FileStorage(stream=BytesIO(file_bytes), filename=filename, content_type=file.content_type)

def get_file(file_group_id: int, filename: str) -> FileStorage | None:
    s3_key = f"{file_group_id}/{filename}"
    client = ursa_storage.client
    if client is None:
        ursa_storage.init_client()
        client = ursa_storage.client
    try:
        resp = client.get_object(Bucket=S3_BUCKET, Key=s3_key)
        return FileStorage(stream=BytesIO(resp["Body"].read()), filename=filename)
    except ClientError as e:
        code = e.response.get("Error", {}).get("Code")
        if code in ("NoSuchKey", "404"):
            return None
        raise

def delete_file_group_from_s3(file_group_id: str) -> bool:
    prefix = f"{file_group_id}/"
    client = ursa_storage.client
    if client is None:
        ursa_storage.init_client()
        client = ursa_storage.client
    response = client.list_objects_v2(Bucket=S3_BUCKET, Prefix=prefix)

    logger.info(f"Checking for prefix: {prefix}")
    if "Contents" in response:
        logger.info("Found objects: %s", response["Contents"])
        objects_to_delete = [{"Key": obj["Key"]} for obj in response["Contents"]]
        client.delete_objects(Bucket=S3_BUCKET, Delete={"Objects": objects_to_delete})
        logger.info(f"Deleted files for file_group_id {file_group_id} from storage.")
        return True

    logger.info(f"No files found for file_group_id {file_group_id} to delete.")
    return False
    
def move_file_to_file_group(source_key: str, file_group_id: int, file_name: str="RAW_FILE.xlsx") -> FileStorage:
    try:
        client = ursa_storage.client
        if client is None:
            ursa_storage.init_client()
            client = ursa_storage.client
        client.copy_object(
            Bucket=S3_BUCKET,
            CopySource={"Bucket": S3_BUCKET, "Key": source_key},
            Key=f"{file_group_id}/{file_name}"
        )
        client.delete_object(Bucket=S3_BUCKET, Key=source_key)
        input_file = get_file(file_group_id, file_name)
        return input_file
    except ClientError as e:
        logger = setup_logger(__name__)
        logger.error("Error moving file: %s", e)
        return None
    
def save_file_to_s3(file: FileStorage) -> str:
    s3_key = file.filename
    file.stream.seek(0)
    data = file.stream.read()
    client = ursa_storage.client
    if client is None:
        ursa_storage.init_client()
        client = ursa_storage.client
    client.upload_fileobj(
        Fileobj=BytesIO(data),
        Bucket=S3_BUCKET,
        Key=s3_key,
        ExtraArgs={"ContentType": file.content_type or "application/octet-stream"},
    )
    return s3_key