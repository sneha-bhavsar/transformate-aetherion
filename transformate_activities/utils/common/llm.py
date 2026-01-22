import os
import time
import pandas as pd
import re
import ast
from concurrent.futures import ThreadPoolExecutor, as_completed
from agent_lib.llm.gemini import Gemini
from agent_lib.llm.models import GeminiConfig
from dotenv import load_dotenv
from common_lib.utils.logger import setup_logger

load_dotenv()

MODEL_NAME = os.getenv("GEMINI_MODEL_NAME")

logger = setup_logger(__name__)


def _get_client() -> Gemini:
    return Gemini(
        GeminiConfig(
            model_id=MODEL_NAME,
            google_api_key=os.getenv("GEMINI_API_KEY", ""),
        )
    )


def extract_json_candidate(text: str):
    """
    Try to extract and parse a JSON-like object from text.
    Returns parsed object (dict or list of dicts) if valid, else None.
    """
    # Strip possible code fences
    text = re.sub(r"^```[\s\S]*?\n", "", text.strip())
    text = re.sub(r"```$", "", text.strip())

    # Replace JSON literals for Python eval
    text = (
        text.replace("null", "None").replace("true", "True").replace("false", "False")
    )

    try:
        parsed = ast.literal_eval(text)

        # Case 1: Dict
        if isinstance(parsed, dict):
            return parsed

        # Case 2: List of dicts
        if isinstance(parsed, list) and all(isinstance(item, dict) for item in parsed):
            return parsed

    except Exception:
        return None

    return None


def process_prompt(prompt, index, expected_object: str = "json"):
    attempts = 0
    client = _get_client()
    while attempts <= 4:
        try:
            # Use the ursa Gemini adapter sync API; it returns a message-like object with .content
            response = client.generate_content(prompt)
            if not hasattr(response, "text") or not response.text:
                raise ValueError("Invalid LLM response, triggering retry")

            text = response.text.strip()

            parsed = extract_json_candidate(text)
            if parsed is None:
                raise ValueError(
                    "No valid JSON/dict structure found in response, retrying"
                )

            return index, parsed

        except Exception as e:
            logger.info("Error for prompt %s: %s", index, e)
            attempts += 1
            time.sleep(2**attempts)

    return index, None


def process_llm(prompts, expected_object: str = "json"):
    results = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(process_prompt, prompt, i, expected_object)
            for i, prompt in enumerate(prompts)
        ]
        for future in as_completed(futures):
            idx, result = future.result()
            if result:
                results.append({"index": idx, "response": result})
    llm_outputs = pd.DataFrame(results).sort_values("index").reset_index(drop=True)
    return llm_outputs
