from typing import TypedDict, Optional, Dict, Any, List


class PipelineError(TypedDict):
    """Structured error recorded in graph state when a critical node fails."""
    code: str
    message: str
    node: str
    retryable: bool


class LLMTelemetryEntry(TypedDict):
    """Per-node LLM call telemetry."""
    node: str
    model: str
    fallback_used: bool
    latency_ms: float
    prompt_tokens: Optional[int]
    completion_tokens: Optional[int]
    total_tokens: Optional[int]


class ComplaintState(TypedDict):
    """
    LangGraph State TypedDict for the Complaint Management workflow.
    """
    # --- System / Input ---
    # The raw message or extracted document text provided by the user
    raw_input: Optional[str]
    # Classified type: "new", "edit", or "document"
    input_type: Optional[str]

    # --- System / Output ---
    # The final natural language message the bot sends to the user
    chat_reply: Optional[str]
    # Structured error if a critical step (routing/extraction) failed
    error: Optional[PipelineError]
    # Non-fatal warnings (e.g., risk or completeness unavailable after extraction succeeded)
    warnings: Optional[List[str]]
    # Per-node LLM telemetry captured during this invocation
    telemetry: Optional[List[LLMTelemetryEntry]]

    # Internal: Tracks delta updates during an edit flow before merging
    _delta: Optional[Dict[str, Any]]

    # --- Complaint Record Fields ---
    # Origin & Customer Details
    complaint_source: Optional[str]
    customer_name: Optional[str]

    # Product & Batch Identification
    product_name: Optional[str]
    product_strength_grade: Optional[str]
    batch_lot_number: Optional[str]
    manufacturing_date: Optional[str]
    expiry_date: Optional[str]
    quantity_affected: Optional[float]
    quantity_unit: Optional[str]

    # Complaint Details
    complaint_type: Optional[str]
    complaint_date: Optional[str]
    complaint_description: Optional[str]

    # Initial Assessment & Priority
    initial_severity: Optional[str]
    priority: Optional[str]

    # AI Co-Pilot Risk Assessment
    risk_severity: Optional[str]
    recommended_action: Optional[str]
    risk_rationale: Optional[str]

    # Completeness Checker
    completeness_check: Optional[Dict[str, Any]]
