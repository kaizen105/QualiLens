import json
import re
from typing import Type, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


class LLMParseError(Exception):
    """Exception raised when JSON parsing of LLM output fails."""
    pass


class LLMSchemaValidationError(LLMParseError):
    """Exception raised when parsed LLM JSON violates the expected Pydantic schema."""
    pass


def parse_llm_json(raw_response: str) -> dict:
    """
    Safely parses JSON output from an LLM, stripping markdown fences if present.
    Raises LLMParseError if the output is not a valid JSON object (dict).
    """
    if not isinstance(raw_response, str) or not raw_response.strip():
        raise LLMParseError("LLM output was empty.")

    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw_response)
    if match:
        clean_json_str = match.group(1)
    else:
        clean_json_str = raw_response

    clean_json_str = clean_json_str.strip()

    try:
        parsed_dict = json.loads(clean_json_str)
    except json.JSONDecodeError as e:
        raise LLMParseError(f"Failed to decode JSON: {e}") from e

    if not isinstance(parsed_dict, dict):
        raise LLMParseError("Expected a JSON object (dict), but got a different type.")
    return parsed_dict


def parse_and_validate_llm_output(raw_response: str, schema: Type[T]) -> T:
    """
    Parses raw LLM output into JSON and strictly validates it against a Pydantic schema.
    Raises LLMParseError on malformed JSON or LLMSchemaValidationError on schema violations.
    """
    parsed_dict = parse_llm_json(raw_response)
    try:
        return schema.model_validate(parsed_dict)
    except ValidationError as exc:
        raise LLMSchemaValidationError(f"LLM output failed {schema.__name__} validation: {exc}") from exc
