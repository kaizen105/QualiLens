import json
import logging
import os
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar

from pydantic import BaseModel

from app.graph.extraction_schemas import (
    ComplaintExtractionEnvelope,
    EditDeltaExtraction,
    RiskAssessmentOutput,
    RouteOutput,
    SOURCE_FACT_FIELDS,
)
from app.graph.grounding import (
    compute_completeness_check,
    detect_prompt_injection,
    escape_untrusted_text,
    verify_fact_extraction,
)
from app.graph.prompts import (
    EDIT_DELTA_SYSTEM_PROMPT,
    EDIT_DELTA_USER_PROMPT,
    EXTRACTION_SYSTEM_PROMPT,
    EXTRACTION_USER_PROMPT,
    GENERATE_REPLY_SYSTEM_PROMPT,
    GENERATE_REPLY_USER_PROMPT,
    RISK_SYSTEM_PROMPT,
    RISK_USER_PROMPT,
    ROUTE_SYSTEM_PROMPT,
    ROUTE_USER_PROMPT,
)
from app.graph.state import ComplaintState, LLMTelemetryEntry, PipelineError
from app.graph.utils import LLMParseError, LLMSchemaValidationError, parse_and_validate_llm_output
from app.services.llm_client import (
    LLMCallError,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMResponseError,
    LLMResult,
    LLMUnavailableError,
    call_llm_with_telemetry,
)

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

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

_SYSTEM_STATE_KEYS = {
    "raw_input",
    "input_type",
    "chat_reply",
    "error",
    "warnings",
    "telemetry",
    "field_evidence",
    "unverified_candidates",
    "model_interpretations",
}


def _clean_state_for_prompt(state: ComplaintState) -> str:
    """Converts verified complaint fields in state into a clean JSON string for prompt context."""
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
    if isinstance(exc, (LLMParseError, LLMSchemaValidationError, LLMResponseError)):
        return {
            "code": "LLM_INVALID_RESPONSE",
            "message": "AI service returned an invalid or malformed structured response. Please try again.",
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


def _invoke_validated_llm(
    *,
    node_name: str,
    system_prompt: str,
    user_prompt: str,
    schema: Type[T],
    existing_telemetry: Optional[List[LLMTelemetryEntry]],
) -> Tuple[Optional[T], List[LLMTelemetryEntry], Optional[PipelineError]]:
    """
    Calls the LLM in JSON mode with system/user separation, validates against a strict
    Pydantic schema, and performs at most 1 fallback-model retry on parse/schema errors.
    """
    telemetry = list(existing_telemetry or [])
    try:
        result = call_llm_with_telemetry(
            user_prompt,
            system_prompt=system_prompt,
            json_mode=True,
        )
        telemetry = _append_telemetry(telemetry, node_name, result)
        validated = parse_and_validate_llm_output(result.content, schema)
        return validated, telemetry, None
    except (LLMParseError, LLMSchemaValidationError, LLMResponseError) as parse_err:
        logger.warning("%s output failed validation, retrying once with fallback model: %s", node_name, parse_err)
        retry_user_prompt = (
            f"{user_prompt}\n\n"
            f"CORRECTION REQUIRED: Previous output failed schema validation ({parse_err}). "
            "Return ONLY valid JSON matching the exact schema."
        )
        fallback_model = os.getenv("GROQ_FALLBACK_MODEL", "llama-3.3-70b-versatile")
        try:
            retry_result = call_llm_with_telemetry(
                retry_user_prompt,
                model=fallback_model,
                system_prompt=system_prompt,
                json_mode=True,
            )
            telemetry = _append_telemetry(telemetry, f"{node_name}_retry", retry_result)
            validated = parse_and_validate_llm_output(retry_result.content, schema)
            return validated, telemetry, None
        except (LLMCallError, LLMParseError, LLMSchemaValidationError) as retry_err:
            logger.error("%s retry failed: %s", node_name, retry_err)
            return None, telemetry, _map_exception_to_pipeline_error(retry_err, node_name)
    except LLMCallError as call_err:
        logger.error("%s LLM call failed: %s", node_name, call_err)
        return None, telemetry, _map_exception_to_pipeline_error(call_err, node_name)


def route_input_node(state: ComplaintState) -> dict:
    """
    Node 1: Input Classifier.
    Routes '[FILE_CONTENT]' payloads to document extraction; otherwise classifies as 'new' or 'edit'
    with strict schema validation and 1 retry on malformed output.
    """
    if state.get("error"):
        return {}

    raw_input = state.get("raw_input", "")
    if raw_input.startswith("[FILE_CONTENT]"):
        return {"input_type": "document"}

    user_prompt = ROUTE_USER_PROMPT.format(user_input=escape_untrusted_text(raw_input))
    validated, telemetry, err = _invoke_validated_llm(
        node_name="route_input_node",
        system_prompt=ROUTE_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        schema=RouteOutput,
        existing_telemetry=state.get("telemetry"),
    )
    if err is not None or validated is None:
        return {
            "error": err,
            "chat_reply": ERROR_REPLY_ROUTING,
            "telemetry": telemetry,
        }
    return {
        "input_type": validated.input_type,
        "telemetry": telemetry,
    }


def _run_full_extraction(
    state: ComplaintState,
    source_text: str,
    node_name: str,
) -> dict:
    """Shared extraction + Option A evidence verification for new complaints and documents."""
    inj_warnings = detect_prompt_injection(source_text)
    user_prompt = EXTRACTION_USER_PROMPT.format(user_input=escape_untrusted_text(source_text))

    envelope, telemetry, err = _invoke_validated_llm(
        node_name=node_name,
        system_prompt=EXTRACTION_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        schema=ComplaintExtractionEnvelope,
        existing_telemetry=state.get("telemetry"),
    )
    if err is not None or envelope is None:
        return {
            "error": err,
            "chat_reply": ERROR_REPLY_EXTRACTION,
            "telemetry": telemetry,
        }

    verified_fields, field_evidence, unverified_candidates, grounding_warnings = verify_fact_extraction(
        facts_dict=envelope.facts.model_dump(),
        evidence_map=envelope.evidence,
        source_text=source_text,
        only_present_fields=False,
    )

    updates: Dict[str, Any] = {}
    for field in SOURCE_FACT_FIELDS:
        val = verified_fields.get(field)
        if val is not None:
            updates[field] = val
        elif state.get(field) is not None:
            # Guard against wiping pre-existing non-null values on re-extraction
            updates[field] = state.get(field)
        else:
            updates[field] = None

    interpretations = dict(state.get("model_interpretations") or {})
    if envelope.suggested_complaint_type is not None:
        updates["complaint_type"] = envelope.suggested_complaint_type
        interpretations["complaint_type"] = {
            "value": envelope.suggested_complaint_type,
            "source": "llm_inferred",
            "evidence_status": "inferred_model_classification",
        }

    merged_warnings = list(state.get("warnings") or []) + inj_warnings + grounding_warnings
    if merged_warnings:
        updates["warnings"] = merged_warnings

    updates["field_evidence"] = field_evidence
    updates["unverified_candidates"] = unverified_candidates or None
    updates["model_interpretations"] = interpretations or None
    updates["telemetry"] = telemetry
    return updates


def extract_new_complaint_node(state: ComplaintState) -> dict:
    """Node 2A: New Complaint Extraction."""
    if state.get("error"):
        return {}
    return _run_full_extraction(state, state.get("raw_input", ""), "extract_new_complaint_node")


def extract_document_node(state: ComplaintState) -> dict:
    """Node 2C: Document Parsing."""
    if state.get("error"):
        return {}
    raw_input = state.get("raw_input", "")
    if raw_input.startswith("[FILE_CONTENT]"):
        text_content = raw_input.replace("[FILE_CONTENT]", "", 1).strip()
    else:
        text_content = raw_input
    return _run_full_extraction(state, text_content, "extract_document_node")


def extract_edit_delta_node(state: ComplaintState) -> dict:
    """Node 2B: Edit / Delta Extraction with schema validation and Option A quote verification."""
    if state.get("error"):
        return {}

    raw_input = state.get("raw_input", "")
    inj_warnings = detect_prompt_injection(raw_input)
    current_context = _clean_state_for_prompt(state)
    user_prompt = EDIT_DELTA_USER_PROMPT.format(
        current_state=current_context,
        user_input=escape_untrusted_text(raw_input),
    )

    delta_env, telemetry, err = _invoke_validated_llm(
        node_name="extract_edit_delta_node",
        system_prompt=EDIT_DELTA_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        schema=EditDeltaExtraction,
        existing_telemetry=state.get("telemetry"),
    )
    if err is not None or delta_env is None:
        return {
            "error": err,
            "chat_reply": ERROR_REPLY_EDIT,
            "telemetry": telemetry,
        }

    non_null_facts = delta_env.facts.model_dump(exclude_none=True)
    verified_fields, field_evidence, unverified_candidates, grounding_warnings = verify_fact_extraction(
        facts_dict=non_null_facts,
        evidence_map=delta_env.evidence,
        source_text=raw_input,
        only_present_fields=True,
    )

    return {
        "_delta": {
            "verified_fields": {k: v for k, v in verified_fields.items() if v is not None},
            "suggested_complaint_type": delta_env.suggested_complaint_type,
            "field_evidence": field_evidence,
            "unverified_candidates": unverified_candidates,
            "warnings": inj_warnings + grounding_warnings,
        },
        "telemetry": telemetry,
    }


def merge_state_node(state: ComplaintState) -> dict:
    """
    Node 3: State Merge.
    Deterministically applies verified `_delta` updates while preserving untouched fields and provenance.
    """
    if state.get("error"):
        return {}

    updates: Dict[str, Any] = {}
    delta = state.get("_delta")
    if delta and isinstance(delta, dict):
        verified_fields = delta.get("verified_fields") or {}
        for k, v in verified_fields.items():
            if v is not None:
                updates[k] = v

        suggested_type = delta.get("suggested_complaint_type")
        if suggested_type is not None:
            updates["complaint_type"] = suggested_type
            interpretations = dict(state.get("model_interpretations") or {})
            interpretations["complaint_type"] = {
                "value": suggested_type,
                "source": "llm_inferred",
                "evidence_status": "inferred_model_classification",
            }
            updates["model_interpretations"] = interpretations

        existing_evidence = dict(state.get("field_evidence") or {})
        delta_evidence = delta.get("field_evidence") or {}
        for field_name, ev_entry in delta_evidence.items():
            existing_evidence[field_name] = ev_entry
        if existing_evidence:
            updates["field_evidence"] = existing_evidence

        existing_unverified = dict(state.get("unverified_candidates") or {})
        for verified_key in verified_fields:
            existing_unverified.pop(verified_key, None)
        for unverified_key, unverified_entry in (delta.get("unverified_candidates") or {}).items():
            existing_unverified[unverified_key] = unverified_entry
        updates["unverified_candidates"] = existing_unverified or None

        delta_warnings = delta.get("warnings") or []
        if delta_warnings:
            updates["warnings"] = list(state.get("warnings") or []) + list(delta_warnings)

    updates["_delta"] = None
    return updates


def risk_assessment_node(state: ComplaintState) -> dict:
    """
    Node 4: Preliminary AI Risk Assessment.
    On failure after successful extraction, marks risk as Unavailable and records a warning.
    """
    if state.get("error"):
        return {}

    current_context = _clean_state_for_prompt(state)
    user_prompt = RISK_USER_PROMPT.format(current_state=current_context)

    risk_out, telemetry, err = _invoke_validated_llm(
        node_name="risk_assessment_node",
        system_prompt=RISK_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        schema=RiskAssessmentOutput,
        existing_telemetry=state.get("telemetry"),
    )
    if err is not None or risk_out is None:
        logger.warning("risk_assessment_node failed after extraction: %s", err)
        warnings = list(state.get("warnings") or [])
        warnings.append("Risk assessment unavailable due to an AI service error.")
        interpretations = dict(state.get("model_interpretations") or {})
        interpretations["risk_assessment"] = {
            "risk_severity": "Unavailable",
            "recommended_action": RISK_UNAVAILABLE_ACTION,
            "risk_rationale": RISK_UNAVAILABLE_RATIONALE,
            "source": "fallback_unavailable",
        }
        return {
            "risk_severity": "Unavailable",
            "recommended_action": RISK_UNAVAILABLE_ACTION,
            "risk_rationale": RISK_UNAVAILABLE_RATIONALE,
            "model_interpretations": interpretations,
            "warnings": warnings,
            "telemetry": telemetry,
        }

    interpretations = dict(state.get("model_interpretations") or {})
    interpretations["risk_assessment"] = {
        "risk_severity": risk_out.risk_severity,
        "recommended_action": risk_out.recommended_action,
        "risk_rationale": risk_out.risk_rationale,
        "source": "llm_inferred",
        "note": "AI-suggested preliminary triage only; not a deterministic QA rubric.",
    }
    return {
        "risk_severity": risk_out.risk_severity,
        "recommended_action": risk_out.recommended_action,
        "risk_rationale": risk_out.risk_rationale,
        "model_interpretations": interpretations,
        "telemetry": telemetry,
    }


def completeness_check_node(state: ComplaintState) -> dict:
    """
    Node 5: Deterministic Completeness Checker.
    Evaluates mandatory verified traceability fields without invoking an LLM.
    """
    if state.get("error"):
        return {}

    return {"completeness_check": compute_completeness_check(state)}


def generate_reply_node(state: ComplaintState) -> dict:
    """
    Node 6: Generate Chat Reply.
    Never runs if an upstream critical error exists; never returns fake success on failure.
    """
    if state.get("error"):
        return {}

    input_type = state.get("input_type", "new")
    current_context = _clean_state_for_prompt(state)
    user_prompt = GENERATE_REPLY_USER_PROMPT.format(
        input_type=input_type,
        current_state=current_context,
    )

    try:
        result = call_llm_with_telemetry(
            user_prompt,
            system_prompt=GENERATE_REPLY_SYSTEM_PROMPT,
            json_mode=False,
        )
        reply = result.content.strip()
        warnings = list(state.get("warnings") or [])
        if warnings:
            reply = f"{reply} (Warnings: {'; '.join(warnings)})"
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
