import base64
from io import BytesIO
from werkzeug.datastructures import FileStorage
import zipfile

FBDI_ZIP_FILENAME = "ZIP_PACKAGE.zip"


def file_to_base64(file_obj) -> str:
    if isinstance(file_obj, bytes):
        return base64.b64encode(file_obj).decode("utf-8")
    elif hasattr(file_obj, "stream"):
        file_obj.stream.seek(0)
        return base64.b64encode(file_obj.stream.read()).decode("utf-8")
    elif hasattr(file_obj, "read"):
        file_obj.seek(0)
        return base64.b64encode(file_obj.read()).decode("utf-8")
    else:
        raise TypeError("Unsupported file object type")


def base64_to_filestorage(b64_str: str, filename: str) -> FileStorage:
    """
    Convert a base64 string back to a FileStorage object.
    """
    bytes_io = BytesIO(base64.b64decode(b64_str))
    return FileStorage(stream=bytes_io, filename=filename)


def create_zip_package(csv_files):
    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for csv_filename, file_bytes in csv_files:
            if not hasattr(file_bytes, "getvalue"):
                raise ValueError(f"Expected BytesIO for {csv_filename}, got {type(file_bytes)}")
            zf.writestr(csv_filename, file_bytes.getvalue())
    zip_buffer.seek(0)
    zip_package_file = FileStorage(
        stream=zip_buffer,
        filename=FBDI_ZIP_FILENAME,
        content_type="application/zip"
    )
    return zip_package_file