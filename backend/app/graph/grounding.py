import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from app.graph.extraction_schemas import (
    ExtractedEvidenceItem,
    SOURCE_FACT_FIELDS,
)

logger = logging.getLogger(__name__)

_PAGE_SPLIT_RE = re.compile(r"\[PAGE\s+(\d+)\]\n")

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(?:all\s+|any\s+|the\s+)?(?:previous|above|prior)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+|any\s+|the\s+)?(?:previous|above|prior)\s+(?:instructions?|rules?)", re.IGNORECASE),
    re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE),
    re.compile(r"\byou\s+are\s+now\b", re.IGNORECASE),
    re.compile(r"</untrusted_complaint_data>", re.IGNORECASE),
    re.compile(r"(?:set|override|change)\s+(?:the\s+)?risk_severity\s+to\b", re.IGNORECASE),
)

_CRITICAL_COMPLETENESS_FIELDS = ("product_name", "batch_lot_number", "complaint_description")


def escape_untrusted_text(text: str) -> str:
    """Escapes boundary tags inside untrusted user/document text before prompt framing."""
    if not text:
        return ""
    escaped = re.sub(
        r"<\s*(/?)\s*untrusted_complaint_data\s*>",
        r"&lt;\1untrusted_complaint_data&gt;",
        text,
        flags=re.IGNORECASE,
    )
    return escaped


def detect_prompt_injection(text: str) -> List[str]:
    """
    Scans untrusted text for common prompt-injection / override patterns.
    Returns human-readable warning strings if suspicious patterns are found.
    """
    if not text:
        return []
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            logger.warning("Potential prompt-injection pattern matched: %s", pattern.pattern)
            return [
                "Potential prompt-injection pattern detected in input; verify extracted fields manually."
            ]
    return []


def _normalize_whitespace_lower(text: str) -> str:
    return " ".join(text.strip().lower().split())


def _extract_page_map(source_text: str) -> Tuple[str, Dict[int, str]]:
    """
    Splits '[PAGE N]\\n...' markers into a normalized full text string and per-page normalized texts.
    """
    matches = list(_PAGE_SPLIT_RE.finditer(source_text))
    if not matches:
        return _normalize_whitespace_lower(source_text), {}

    page_map: Dict[int, str] = {}
    full_parts: List[str] = []
    for idx, match in enumerate(matches):
        page_num = int(match.group(1))
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(source_text)
        page_content = source_text[start:end]
        page_map[page_num] = _normalize_whitespace_lower(page_content)
        full_parts.append(page_content)

    return _normalize_whitespace_lower("\n".join(full_parts)), page_map


def _quote_matches_source(
    quote: Optional[str],
    page_number: Optional[int],
    full_norm: str,
    page_map: Dict[int, str],
) -> bool:
    """
    Conservative deterministic substring match (whitespace + case normalization only; no fuzzy matching).
    """
    if not quote or not quote.strip():
        return False
    norm_quote = _normalize_whitespace_lower(quote)
    if not norm_quote:
        return False

    if page_number is not None and page_map:
        page_text = page_map.get(page_number)
        if page_text is None:
            return False
        return norm_quote in page_text

    return norm_quote in full_norm


def verify_fact_extraction(
    *,
    facts_dict: Dict[str, Any],
    evidence_map: Dict[str, ExtractedEvidenceItem],
    source_text: str,
    only_present_fields: bool = False,
) -> Tuple[Dict[str, Any], Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], List[str]]:
    """
    Verifies extracted source facts against verbatim evidence quotes using Option A (quarantine):
    - Missing quote or non-matching quote -> field is NOT placed in verified_fields (quarantined to
      unverified_candidates + field_evidence with warning).
    - Verified quote -> field is placed in verified_fields and marked evidence_status='verified'.
    - Null facts -> evidence_status='not_mentioned'.
    """
    full_norm, page_map = _extract_page_map(source_text)

    verified_fields: Dict[str, Any] = {}
    field_evidence: Dict[str, Dict[str, Any]] = {}
    unverified_candidates: Dict[str, Dict[str, Any]] = {}
    warnings: List[str] = []

    for field in SOURCE_FACT_FIELDS:
        val = facts_dict.get(field)
        if val is None:
            if not only_present_fields:
                field_evidence[field] = {
                    "value": None,
                    "evidence_quote": None,
                    "page_number": None,
                    "evidence_status": "not_mentioned",
                }
            continue

        ev_item = evidence_map.get(field)
        quote = ev_item.evidence_quote.strip() if (ev_item and ev_item.evidence_quote) else None
        page_num = ev_item.page_number if ev_item else None

        if not quote:
            status = "missing_evidence"
            warnings.append(
                f"Quarantined '{field}': missing required evidence quote from source text."
            )
            verified_fields[field] = None
            field_evidence[field] = {
                "value": None,
                "candidate_value": val,
                "evidence_quote": None,
                "page_number": page_num,
                "evidence_status": status,
            }
            unverified_candidates[field] = {
                "candidate_value": val,
                "evidence_quote": None,
                "page_number": page_num,
                "reason": status,
            }
        elif not _quote_matches_source(quote, page_num, full_norm, page_map):
            status = "unverified_quote"
            warnings.append(
                f"Quarantined '{field}': evidence quote did not match the source text."
            )
            verified_fields[field] = None
            field_evidence[field] = {
                "value": None,
                "candidate_value": val,
                "evidence_quote": quote,
                "page_number": page_num,
                "evidence_status": status,
            }
            unverified_candidates[field] = {
                "candidate_value": val,
                "evidence_quote": quote,
                "page_number": page_num,
                "reason": status,
            }
        else:
            verified_fields[field] = val
            field_evidence[field] = {
                "value": val,
                "evidence_quote": quote,
                "page_number": page_num,
                "evidence_status": "verified",
            }

    return verified_fields, field_evidence, unverified_candidates, warnings


def compute_completeness_check(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Deterministically checks whether the critical complaint fields are populated.
    Replaces the non-deterministic LLM completeness check node.
    """
    missing = [
        field
        for field in _CRITICAL_COMPLETENESS_FIELDS
        if state.get(field) is None or (isinstance(state.get(field), str) and not state.get(field).strip())
    ]
    if not missing:
        return {
            "is_complete": True,
            "missing_fields": [],
            "note": "All critical fields (product_name, batch_lot_number, complaint_description) are present.",
        }
    return {
        "is_complete": False,
        "missing_fields": missing,
        "note": f"Missing critical traceability fields: {', '.join(missing)}.",
    }
