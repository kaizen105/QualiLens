import hashlib
import json
import re
from datetime import datetime
from typing import Any, Dict, Optional, Tuple

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ISO_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
_SLASH_MONTH_RE = re.compile(r"^(0?[1-9]|1[0-2])[/-](\d{4})$")
_MONTH_YEAR_FORMATS = ("%B %Y", "%b %Y", "%B, %Y", "%b, %Y")
_FULL_TEXT_DATE_FORMATS = ("%d %B %Y", "%d %b %Y", "%B %d, %Y", "%b %d, %Y", "%B %d %Y", "%b %d %Y")


def normalize_date_value(raw_val: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """
    Normalizes date strings while preserving month-level precision and unparseable text.

    - Full ISO or parseable full dates -> 'YYYY-MM-DD'
    - Month-level dates ('March 2026', 'Mar 2026', '2026-03', '03/2026') -> 'YYYY-MM' (never invents '-01')
    - Empty/whitespace -> None
    - Unparseable text -> preserved verbatim alongside a warning string
    """
    if raw_val is None:
        return None, None

    s = raw_val.strip()
    if not s:
        return None, None

    if _ISO_DATE_RE.match(s):
        try:
            datetime.strptime(s, "%Y-%m-%d")
            return s, None
        except ValueError:
            return s, f"Unparseable date text preserved: '{s}'"

    if _ISO_MONTH_RE.match(s):
        try:
            datetime.strptime(s, "%Y-%m")
            return s, None
        except ValueError:
            return s, f"Unparseable date text preserved: '{s}'"

    slash_match = _SLASH_MONTH_RE.match(s)
    if slash_match:
        month, year = int(slash_match.group(1)), int(slash_match.group(2))
        return f"{year:04d}-{month:02d}", None

    titled = " ".join(s.split()).title()
    for fmt in _MONTH_YEAR_FORMATS:
        try:
            dt = datetime.strptime(titled, fmt)
            return f"{dt.year:04d}-{dt.month:02d}", None
        except ValueError:
            continue

    for fmt in _FULL_TEXT_DATE_FORMATS:
        try:
            dt = datetime.strptime(titled, fmt)
            return dt.strftime("%Y-%m-%d"), None
        except ValueError:
            continue

    return s, f"Unparseable date text preserved: '{s}'"


def _norm_lower(val: Optional[str]) -> str:
    if not val:
        return ""
    return " ".join(val.strip().lower().split())


def _norm_batch(val: Optional[str]) -> str:
    if not val:
        return ""
    return " ".join(val.strip().upper().split())


def compute_dedup_hash(
    *,
    product_name: Optional[str],
    batch_lot_number: Optional[str],
    customer_name: Optional[str],
    complaint_source: Optional[str],
    complaint_date: Optional[str],
    complaint_description: Optional[str],
) -> Optional[str]:
    """
    Computes a deterministic SHA-256 deduplication key across 6 distinct positional fields.

    Rules:
    - customer_name and complaint_source occupy separate slots (never merged via OR).
    - Conservative missing-anchor policy: returns None (does not enforce deduplication)
      if product_name or complaint_description is missing, OR if BOTH batch_lot_number is
      missing AND (complaint_date is missing or both customer_name and complaint_source are missing).
    """
    product = _norm_lower(product_name)
    desc = _norm_lower(complaint_description)
    if not product or not desc:
        return None

    batch = _norm_batch(batch_lot_number)
    customer = _norm_lower(customer_name)
    source = _norm_lower(complaint_source)
    c_date = _norm_lower(complaint_date)

    has_strong_anchor = bool(batch) or (bool(c_date) and bool(customer or source))
    if not has_strong_anchor:
        return None

    canonical = (
        f"product={product}"
        f"|batch={batch}"
        f"|customer={customer}"
        f"|source={source}"
        f"|date={c_date}"
        f"|desc={desc}"
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


_SNAPSHOT_TEXT_FIELDS = (
    "complaint_source",
    "customer_name",
    "product_name",
    "product_strength_grade",
    "batch_lot_number",
    "manufacturing_date",
    "expiry_date",
    "quantity_unit",
    "complaint_type",
    "complaint_date",
    "complaint_description",
    "initial_severity",
    "priority",
    "risk_severity",
    "recommended_action",
    "risk_rationale",
    "qa_review_status",
    "qa_reviewer_severity",
    "qa_override_reason",
)


def build_normalized_payload_snapshot(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Builds a canonical normalized snapshot of client-supplied complaint fields
    to determine whether a same-ID retry carries an identical or conflicting payload.
    """
    snapshot: Dict[str, Any] = {}
    for field in _SNAPSHOT_TEXT_FIELDS:
        val = data.get(field)
        if isinstance(val, str):
            val = " ".join(val.strip().split()) or None
        if field in ("manufacturing_date", "expiry_date", "complaint_date") and isinstance(val, str):
            val, _ = normalize_date_value(val)
        snapshot[field] = val

    qty = data.get("quantity_affected")
    snapshot["quantity_affected"] = float(qty) if qty is not None else None

    comp = data.get("completeness_check")
    if comp is not None and hasattr(comp, "model_dump"):
        comp = comp.model_dump()
    snapshot["completeness_check"] = json.loads(json.dumps(comp, sort_keys=True)) if comp is not None else None

    qa_ass = data.get("qa_assessment")
    snapshot["qa_assessment"] = json.loads(json.dumps(qa_ass, sort_keys=True)) if qa_ass is not None else None
    return snapshot
