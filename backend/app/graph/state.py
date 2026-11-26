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
    raw_input: Optional[str]
    input_type: Optional[str]

    # --- System / Output ---
    chat_reply: Optional[str]
    error: Optional[PipelineError]
    warnings: Optional[List[str]]
    telemetry: Optional[List[LLMTelemetryEntry]]

    # --- Provenance & Separation of Facts vs. Interpretations ---
    # Per-field evidence status: verified | missing_evidence | unverified_quote | not_mentioned
    field_evidence: Optional[Dict[str, Dict[str, Any]]]
    # Quarantined extracted candidates whose quotes were missing or did not match source text
    unverified_candidates: Optional[Dict[str, Dict[str, Any]]]
    # Model-assigned interpretations (complaint_type, preliminary risk_assessment) kept separate from source facts
    model_interpretations: Optional[Dict[str, Any]]

    # Internal: Tracks verified/quarantined delta updates during an edit flow before merging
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

    # AI Co-Pilot Preliminary Risk Assessment & Deterministic QA Grounding
    complaint_category: Optional[str]
    qa_signals: Optional[Dict[str, Any]]
    qa_assessment: Optional[Dict[str, Any]]
    risk_severity: Optional[str]
    recommended_action: Optional[str]
    risk_rationale: Optional[str]

    # Deterministic Completeness Checker
    completeness_check: Optional[Dict[str, Any]]
