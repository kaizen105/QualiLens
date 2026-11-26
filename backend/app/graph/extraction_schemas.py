from typing import Dict, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

SOURCE_FACT_FIELDS = (
    "complaint_source",
    "customer_name",
    "product_name",
    "product_strength_grade",
    "batch_lot_number",
    "manufacturing_date",
    "expiry_date",
    "quantity_affected",
    "quantity_unit",
    "complaint_date",
    "complaint_description",
)

_ALLOWED_EVIDENCE_KEYS = set(SOURCE_FACT_FIELDS) | {"complaint_type", "suggested_complaint_type"}
_ALLOWED_RISK_SEVERITIES = {
    "minor": "Minor",
    "major": "Major",
    "critical": "Critical",
}


class RouteOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_type: Literal["new", "edit"]


class ExtractedEvidenceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_quote: Optional[str] = None
    page_number: Optional[int] = Field(None, ge=1)


class ComplaintFactsExtraction(BaseModel):
    """Source-grounded factual fields extracted strictly from the complaint input."""
    model_config = ConfigDict(extra="forbid")

    complaint_source: Optional[str] = None
    customer_name: Optional[str] = None
    product_name: Optional[str] = None
    product_strength_grade: Optional[str] = None
    batch_lot_number: Optional[str] = None
    manufacturing_date: Optional[str] = None
    expiry_date: Optional[str] = None
    quantity_affected: Optional[float] = Field(None, ge=0)
    quantity_unit: Optional[str] = None
    complaint_date: Optional[str] = None
    complaint_description: Optional[str] = None

    @field_validator(
        "complaint_source",
        "customer_name",
        "product_name",
        "product_strength_grade",
        "batch_lot_number",
        "manufacturing_date",
        "expiry_date",
        "quantity_unit",
        "complaint_date",
        "complaint_description",
        mode="before",
    )
    @classmethod
    def _normalize_empty_str(cls, value):
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        return value


class ComplaintExtractionEnvelope(BaseModel):
    """
    Validated extraction payload separating source facts, inferred category, and evidence quotes.
    """
    model_config = ConfigDict(extra="forbid")

    facts: ComplaintFactsExtraction
    suggested_complaint_type: Optional[str] = None
    evidence: Dict[str, ExtractedEvidenceItem] = Field(default_factory=dict)

    @field_validator("suggested_complaint_type", mode="before")
    @classmethod
    def _normalize_suggested_type(cls, value):
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        return value

    @field_validator("evidence")
    @classmethod
    def _validate_evidence_keys(cls, value: Dict[str, ExtractedEvidenceItem]):
        unknown = set(value.keys()) - _ALLOWED_EVIDENCE_KEYS
        if unknown:
            raise ValueError(f"Unknown evidence field keys: {sorted(unknown)}")
        return value


class EditDeltaExtraction(BaseModel):
    """Validated delta payload for conversational edits/corrections."""
    model_config = ConfigDict(extra="forbid")

    facts: ComplaintFactsExtraction = Field(default_factory=ComplaintFactsExtraction)
    suggested_complaint_type: Optional[str] = None
    evidence: Dict[str, ExtractedEvidenceItem] = Field(default_factory=dict)

    @field_validator("suggested_complaint_type", mode="before")
    @classmethod
    def _normalize_suggested_type(cls, value):
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        return value

    @field_validator("evidence")
    @classmethod
    def _validate_evidence_keys(cls, value: Dict[str, ExtractedEvidenceItem]):
        unknown = set(value.keys()) - _ALLOWED_EVIDENCE_KEYS
        if unknown:
            raise ValueError(f"Unknown evidence field keys: {sorted(unknown)}")
        return value


class RiskAssessmentOutput(BaseModel):
    """Validated AI-suggested preliminary risk assessment (not a deterministic QA rubric)."""
    model_config = ConfigDict(extra="forbid")

    risk_severity: Literal["Minor", "Major", "Critical"]
    recommended_action: str = Field(..., min_length=1)
    risk_rationale: str = Field(..., min_length=1)

    @field_validator("risk_severity", mode="before")
    @classmethod
    def _normalize_severity(cls, value):
        if isinstance(value, str):
            mapped = _ALLOWED_RISK_SEVERITIES.get(value.strip().lower())
            if mapped:
                return mapped
        return value
