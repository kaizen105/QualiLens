import json
import re

class LLMParseError(Exception):
    """Exception raised when JSON parsing of LLM output fails."""
    pass

def parse_llm_json(raw_response: str) -> dict:
    """
    Safely parses JSON output from an LLM.
    
    Why this helper?
    Small models (like 8B/9B) often ignore instructions to "output ONLY JSON" and 
    will wrap their response in markdown code fences (```json ... ```) or add conversational 
    prefixes like "Here is the JSON:". This function strips that out before attempting 
    to parse with the strict Python `json` library.
    
    Args:
        raw_response: The raw string returned by the LLM.
        
    Returns:
        dict: The parsed JSON object.
        
    Raises:
        LLMParseError: If parsing fails even after cleanup.
    """
    # 1. Clean up markdown code blocks if present
    # This regex looks for ```json (or just ```) and extracts everything inside it.
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw_response)
    if match:
        clean_json_str = match.group(1)
    else:
        # If no code blocks, assume the whole response might be JSON
        clean_json_str = raw_response

    # 2. Strip leading/trailing whitespace
    clean_json_str = clean_json_str.strip()

    # 3. Attempt to parse
    try:
        parsed_dict = json.loads(clean_json_str)
        if not isinstance(parsed_dict, dict):
            raise LLMParseError("Expected a JSON object (dict), but got a different type.")
        return parsed_dict
    except json.JSONDecodeError as e:
        raise LLMParseError(f"Failed to decode JSON: {e}\nRaw output was: {raw_response}")
