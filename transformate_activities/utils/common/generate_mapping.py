import json
import re
import os
from config.config import MAPPINGS_FILE_NAME
from utils.common.prompts import COLUMN_MAPPING_PROMPTS
from utils.common.llm import process_llm
from utils.common.storage import save_file
from io import BytesIO
from werkzeug.datastructures import FileStorage
from common_lib.utils.logger import setup_logger

def _extract_text_from_response(resp):
    """
    Robustly extract textual content from a response item that may be:
      - an object with .text
      - a dict with 'text'
      - a pandas Series (try iloc[0])
      - a list/tuple (take first element then recurse)
      - a plain string
      - anything else -> str()
    """
    try:
        # If list/tuple, take the first element and recurse
        if isinstance(resp, (list, tuple)):
            if len(resp) == 0:
                return ""
            return _extract_text_from_response(resp[0])

        # object with .text attribute
        if hasattr(resp, "text"):
            return resp.text

        # dict-like
        if isinstance(resp, dict):
            if "text" in resp and resp["text"] is not None:
                return resp["text"]
            # fallback: try common keys
            for key in ("content", "output", "result"):
                if key in resp and resp[key] is not None:
                    return resp[key]
            return json.dumps(resp)

        # pandas Series / Index / DataFrame row-like (duck-type)
        # avoid importing pandas here to keep light; check for .iloc
        if hasattr(resp, "iloc"):
            try:
                candidate = resp.iloc[0]
                return _extract_text_from_response(candidate)
            except Exception:
                # fallback to string conversion
                return str(resp)

        # bytes
        if isinstance(resp, (bytes, bytearray)):
            try:
                return resp.decode("utf-8", errors="ignore")
            except Exception:
                return str(resp)

        # plain string or other primitive
        return str(resp)

    except Exception as e:
        # last-resort fallback
        return str(resp)
logger = setup_logger(__name__)


def generate_mappings_with_ai(input_columns, output_columns, batch_identifier=None, module_name=None):
    """
    Generate column mappings using AI. Returns dict (possibly empty on failure).
    """
    try:
        prompt_template = COLUMN_MAPPING_PROMPTS.get(module_name)
        if not prompt_template:
            raise ValueError(f"No prompt template found for module: {module_name}")

        batch_identifier_safe = batch_identifier if batch_identifier is not None else ""

        format_kwargs = {
            "input_columns": json.dumps(input_columns, indent=2),
            "output_columns": json.dumps(output_columns, indent=2),
            "batch_identifier": batch_identifier_safe
        }

        prompt = prompt_template.format(**format_kwargs)

        max_retry = 0
        mappings = None

        while max_retry < 5:
            responses = process_llm([prompt])

            # now responses["response"].iloc[0] is already dict or list[dict]
            candidate = responses["response"].iloc[0]

            if isinstance(candidate, dict):
                mappings = candidate
                break
            elif isinstance(candidate, list) and all(isinstance(x, dict) for x in candidate):
                # in case LLM returned a list of mappings, merge into one
                merged = {}
                for d in candidate:
                    merged.update(d)
                mappings = merged
                break
            else:
                logger.info("LLM response not usable as dict, retrying...")
                max_retry += 1
                continue

        if mappings is None:
            raise ValueError("No valid mappings found after retries")

        return mappings

    except Exception as e:
        logger.error("Error generating mappings: %s", e)
        logger.info("Using default (empty) mappings...")
        raise Exception("Failed to generate mappings")


def generate_mappings(input_columns, output_columns, batch_identifier=None, module_name=None, file_group_id=None):
    """
    Load mappings from file or generate new ones using AI.
    
    Args:
        input_columns (dict): Input sheet columns
        output_columns (dict): Output template columns
        
    Returns:
        dict: Column mappings
    """

    mappings = generate_mappings_with_ai(input_columns, output_columns, batch_identifier, module_name)

    def _clean(obj):
        if isinstance(obj, dict):
            return {k.replace('\\"','').replace('"',''): _clean(v) for k,v in obj.items()}
        if isinstance(obj, list):
            return [_clean(i) for i in obj]
        if isinstance(obj, str):
            return obj.replace('\\"','').replace('"','')
        return obj

    mappings = _clean(mappings)

    buffer = BytesIO()
    # Write JSON to buffer
    buffer.write(json.dumps(mappings, indent=2).encode("utf-8"))
    buffer.seek(0)  # rewind so FileStorage can read from the start

    # Wrap buffer in FileStorage and save
    save_file(FileStorage(stream=buffer, filename=MAPPINGS_FILE_NAME), file_group_id, MAPPINGS_FILE_NAME)
    
    
    return mappings
