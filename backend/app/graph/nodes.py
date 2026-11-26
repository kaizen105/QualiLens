import json
import logging
import os
from typing import Dict, Any, List, Optional, Tuple

from app.graph.state import ComplaintState, LLMTelemetryEntry, PipelineError
from app.graph.utils import parse_llm_json, LLMParseError
from app.services.llm_client import (
    LLMCallError,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMResponseError,
    LLMResult,
    LLMUnavailableError,
    call_llm_with_telemetry,
)
from app.graph.prompts import (
    EXTRACTION_PROMPT, EDIT_DELTA_PROMPT, RISK_ASSESSMENT_PROMPT,
    COMPLETENESS_CHECK_PROMPT, ROUTE_INPUT_PROMPT, GENERATE_REPLY_PROMPT
)

logger = logging.getLogger(__name__)

# Fixed constant replies for failure / degraded paths (never LLM-generated)
ERROR_REPLY_ROUTING = "Unable to classify your input because the AI service failed. Please try again."
ERROR_REPLY_EXTRACTION = "Unable to extract complaint details due to an AI service error. No fields were updated."
ERROR_REPLY_EDIT = "Unable to apply your correction due to an AI service error. Existing form fields were preserved."
WARNING_REPLY_GENERATION_FAILED = (
    "Complaint details were extracted, but the assistant summary could not be generated. "
    "Please review the form fields and warnings."
)
RISK_UNAVAILABLE_ACTION = "Manual QA review required (AI risk assessment unavailable)"
RISK_UNAVAILABLE_RATIONALE = (
    "Automated AI risk assessment failed and could not be completed. "
    "Manual Quality Assurance evaluation is required."
)

_SYSTEM_STATE_KEYS = {"raw_input", "input_type", "chat_reply", "error", "warnings", "telemetry"}


def _clean_state_for_prompt(state: ComplaintState) -> str:
    """Helper to convert the current complaint state into a clean JSON string for context."""
    clean_dict = {
        k: v
        for k, v in state.items()
        if not k.startswith("_") and k not in _SYSTEM_STATE_KEYS and v is not None
    }
    return json.dumps(clean_dict, indent=2)


def _append_telemetry(
    existing: Optional[List[LLMTelemetryEntry]],
    node_name: str,
    result: LLMResult,
) -> List[LLMTelemetryEntry]:
    entries = list(existing or [])
    entries.append(
        {
            "node": node_name,
            "model": result.model,
            "fallback_used": result.fallback_used,
            "latency_ms": result.latency_ms,
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "total_tokens": result.total_tokens,
        }
    )
    return entries


def _map_exception_to_pipeline_error(exc: Exception, node_name: str) -> PipelineError:
    if isinstance(exc, LLMConfigurationError):
        return {
            "code": "LLM_NOT_CONFIGURED",
            "message": "AI service is not configured.",
            "node": node_name,
            "retryable": False,
        }
    if isinstance(exc, LLMRateLimitError):
        return {
            "code": "LLM_RATE_LIMITED",
            "message": "AI service rate limit reached. Please retry shortly.",
            "node": node_name,
            "retryable": True,
        }
    if isinstance(exc, (LLMParseError, LLMResponseError)):
        return {
            "code": "LLM_INVALID_RESPONSE",
            "message": "AI service returned an invalid response. Please try again.",
            "node": node_name,
            "retryable": True,
        }
    if isinstance(exc, LLMUnavailableError):
        return {
            "code": "LLM_UNAVAILABLE",
            "message": "AI service is temporarily unavailable. Please try again.",
            "node": node_name,
            "retryable": True,
        }
    return {
        "code": "LLM_UNAVAILABLE",
        "message": "AI service failed to process the request.",
        "node": node_name,
        "retryable": True,
    }


def route_input_node(state: ComplaintState) -> dict:
    """
    Node 1: Input Classifier.
    Routes '[FILE_CONTENT]' payloads to document extraction; otherwise classifies as 'new' or 'edit'.
    Fails loudly with state['error'] if the LLM call or JSON parse fails.
    """
    if state.get("error"):
        return {}

    raw_input = state.get("raw_input", "")
    if raw_input.startswith("[FILE_CONTENT]"):
        return {"input_type": "document"}

    prompt = ROUTE_INPUT_PROMPT.format(user_input=raw_input)
    try:
        result = call_llm_with_telemetry(prompt)
        parsed = parse_llm_json(result.content)
        input_type = parsed.get("input_type")
        if input_type not in ("new", "edit"):
            raise LLMParseError(f"Unexpected input_type: {input_type!r}")
        return {
            "input_type": input_type,
            "telemetry": _append_telemetry(state.get("telemetry"), "route_input_node", result),
        }
    except (LLMCallError, LLMParseError) as exc:
        logger.warning("route_input_node failed: %s", exc)
        return {
            "error": _map_exception_to_pipeline_error(exc, "route_input_node"),
            "chat_reply": ERROR_REPLY_ROUTING,
        }


def _perform_extraction(
    raw_input: str,
    node_name: str,
    existing_telemetry: Optional[List[LLMTelemetryEntry]],
) -> Tuple[Optional[dict], List[LLMTelemetryEntry], Optional[PipelineError]]:
    """Shared helper for new complaint and document extraction."""
    prompt = EXTRACTION_PROMPT.format(user_input=raw_input)
    telemetry = list(existing_telemetry or [])

    try:
        result = call_llm_with_telemetry(prompt)
        telemetry = _append_telemetry(telemetry, node_name, result)
        return parse_llm_json(result.content), telemetry, None
    except (LLMParseError, LLMResponseError) as parse_err:
        logger.warning("%s JSON parse failed, retrying with fallback model: %s", node_name, parse_err)
        retry_prompt = prompt + "\n\nCRITICAL: YOU MUST OUTPUT ONLY VALID JSON. NO MARKDOWN, NO PROSE."
        fallback_model = os.getenv("GROQ_FALLBACK_MODEL", "llama-3.3-70b-versatile")
        try:
            retry_result = call_llm_with_telemetry(retry_prompt, model=fallback_model)
            telemetry = _append_telemetry(telemetry, f"{node_name}_retry", retry_result)
            return parse_llm_json(retry_result.content), telemetry, None
        except (LLMCallError, LLMParseError) as retry_err:
            logger.error("%s retry failed: %s", node_name, retry_err)
            return None, telemetry, _map_exception_to_pipeline_error(retry_err, node_name)
    except LLMCallError as call_err:
        logger.error("%s LLM call failed: %s", node_name, call_err)
        return None, telemetry, _map_exception_to_pipeline_error(call_err, node_name)


def extract_new_complaint_node(state: ComplaintState) -> dict:
    """Node 2A: New Complaint Extraction."""
    if state.get("error"):
        return {}

    extracted, telemetry, err = _perform_extraction(
        state.get("raw_input", ""),
        "extract_new_complaint_node",
        state.get("telemetry"),
    )
    if err is not None or extracted is None:
        return {
            "error": err,
            "chat_reply": ERROR_REPLY_EXTRACTION,
            "telemetry": telemetry,
        }
    return {**extracted, "telemetry": telemetry}


def extract_edit_delta_node(state: ComplaintState) -> dict:
    """Node 2B: Edit / Delta Extraction."""
    if state.get("error"):
        return {}

    current_context = _clean_state_for_prompt(state)
    prompt = EDIT_DELTA_PROMPT.format(current_state=current_context, user_input=state.get("raw_input", ""))

    try:
        result = call_llm_with_telemetry(prompt)
        delta = parse_llm_json(result.content)
        return {
            "_delta": delta,
            "telemetry": _append_telemetry(state.get("telemetry"), "extract_edit_delta_node", result),
        }
    except (LLMCallError, LLMParseError) as exc:
        logger.error("extract_edit_delta_node failed: %s", exc)
        return {
            "error": _map_exception_to_pipeline_error(exc, "extract_edit_delta_node"),
            "chat_reply": ERROR_REPLY_EDIT,
        }


def extract_document_node(state: ComplaintState) -> dict:
    """Node 2C: Document Parsing."""
    if state.get("error"):
        return {}

    raw_input = state.get("raw_input", "")
    if raw_input.startswith("[FILE_CONTENT]"):
        text_content = raw_input.replace("[FILE_CONTENT]", "", 1).strip()
    else:
        text_content = raw_input

    extracted, telemetry, err = _perform_extraction(
        text_content,
        "extract_document_node",
        state.get("telemetry"),
    )
    if err is not None or extracted is None:
        return {
            "error": err,
            "chat_reply": ERROR_REPLY_EXTRACTION,
            "telemetry": telemetry,
        }
    return {**extracted, "telemetry": telemetry}


def merge_state_node(state: ComplaintState) -> dict:
    """
    Node 3: State Merge.
    Deterministically applies `_delta` updates without allowing null overwrites.
    """
    if state.get("error"):
        return {}

    updates: Dict[str, Any] = {}
    delta = state.get("_delta")
    if delta and isinstance(delta, dict):
        for k, v in delta.items():
            if v is not None:
                updates[k] = v

    updates["_delta"] = None
    return updates


def risk_assessment_node(state: ComplaintState) -> dict:
    """
    Node 4: Risk Assessment.
    On failure after successful extraction, marks risk as Unavailable and records a warning.
    """
    if state.get("error"):
        return {}

    current_context = _clean_state_for_prompt(state)
    prompt = RISK_ASSESSMENT_PROMPT.format(current_state=current_context)

    try:
        result = call_llm_with_telemetry(prompt)
        parsed = parse_llm_json(result.content)
        return {
            "risk_severity": parsed.get("risk_severity"),
            "recommended_action": parsed.get("recommended_action"),
            "risk_rationale": parsed.get("risk_rationale"),
            "telemetry": _append_telemetry(state.get("telemetry"), "risk_assessment_node", result),
        }
    except (LLMCallError, LLMParseError) as exc:
        logger.warning("risk_assessment_node failed after extraction: %s", exc)
        warnings = list(state.get("warnings") or [])
        warnings.append("Risk assessment unavailable due to an AI service error.")
        return {
            "risk_severity": "Unavailable",
            "recommended_action": RISK_UNAVAILABLE_ACTION,
            "risk_rationale": RISK_UNAVAILABLE_RATIONALE,
            "warnings": warnings,
        }


def completeness_check_node(state: ComplaintState) -> dict:
    """
    Node 5: Completeness Checker.
    On failure after successful extraction, records a warning and does not fabricate completeness.
    """
    if state.get("error"):
        return {}

    current_context = _clean_state_for_prompt(state)
    prompt = COMPLETENESS_CHECK_PROMPT.format(current_state=current_context)

    try:
        result = call_llm_with_telemetry(prompt)
        parsed = parse_llm_json(result.content)
        return {
            "completeness_check": {
                "is_complete": parsed.get("is_complete", False),
                "missing_fields": parsed.get("missing_fields", []),
                "note": parsed.get("note", "Completeness check completed."),
            },
            "telemetry": _append_telemetry(state.get("telemetry"), "completeness_check_node", result),
        }
    except (LLMCallError, LLMParseError) as exc:
        logger.warning("completeness_check_node failed after extraction: %s", exc)
        warnings = list(state.get("warnings") or [])
        warnings.append("Completeness check unavailable due to an AI service error.")
        return {
            "completeness_check": None,
            "warnings": warnings,
        }


def generate_reply_node(state: ComplaintState) -> dict:
    """
    Node 6: Generate Chat Reply.
    Never runs if an upstream critical error exists; never returns fake success on failure.
    """
    if state.get("error"):
        return {}

    input_type = state.get("input_type", "new")
    current_context = _clean_state_for_prompt(state)
    prompt = GENERATE_REPLY_PROMPT.format(
        input_type=input_type,
        current_state=current_context,
    )

    try:
        result = call_llm_with_telemetry(prompt)
        reply = result.content.strip()
        warnings = list(state.get("warnings") or [])
        if warnings:
            reply = f"{reply} (Note: Some automated checks were unavailable; see warnings.)"
        return {
            "chat_reply": reply,
            "telemetry": _append_telemetry(state.get("telemetry"), "generate_reply_node", result),
        }
    except LLMCallError as exc:
        logger.warning("generate_reply_node failed: %s", exc)
        warnings = list(state.get("warnings") or [])
        warnings.append("Assistant reply summary unavailable due to an AI service error.")
        return {
            "chat_reply": WARNING_REPLY_GENERATION_FAILED,
            "warnings": warnings,
        }
