from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from app.services.dedup import normalize_date_value

_ALLOWED_RISK_SEVERITIES = {
    "minor": "Minor",
    "major": "Major",
    "critical": "Critical",
    "unavailable": "Unavailable",
}
_ALLOWED_REVIEWER_SEVERITIES = {
    "minor": "Minor",
    "major": "Major",
    "critical": "Critical",
}


class CompletenessCheckSchema(BaseModel):
    """Sub-schema representing the output of the completeness checker node."""
    model_config = ConfigDict(from_attributes=True)

    is_complete: bool = Field(description="True if all critical fields are present.")
    missing_fields: List[str] = Field(default_factory=list, description="List of missing required fields.")
    note: str = Field(description="Explanation of what is missing and why it's needed.")


class ComplaintCreate(BaseModel):
    """
    Validated request payload for saving a complaint record.
    Server-owned fields (id, created_at, updated_at, status, dedup_hash) are excluded.
    """
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    # Required non-empty core fields
    product_name: str = Field(..., min_length=1, max_length=255)
    complaint_description: str = Field(..., min_length=1, max_length=10000)

    # Origin & Customer Details
    complaint_source: Optional[str] = Field(None, max_length=255)
    customer_name: Optional[str] = Field(None, max_length=255)

    # Product & Batch Identification
    product_strength_grade: Optional[str] = Field(None, max_length=100)
    batch_lot_number: Optional[str] = Field(None, max_length=100)
    manufacturing_date: Optional[str] = Field(None, max_length=100)
    expiry_date: Optional[str] = Field(None, max_length=100)
    quantity_affected: Optional[float] = Field(None, ge=0)
    quantity_unit: Optional[str] = Field(None, max_length=50)

    # Complaint Details
    complaint_type: Optional[str] = Field(None, max_length=255)
    complaint_date: Optional[str] = Field(None, max_length=100)

    # Initial Assessment & Priority
    initial_severity: Optional[str] = Field(None, max_length=50)
    priority: Optional[str] = Field(None, max_length=50)

    # AI Co-Pilot Risk Assessment
    risk_severity: Optional[Literal["Minor", "Major", "Critical", "Unavailable"]] = None
    recommended_action: Optional[str] = Field(None, max_length=500)
    risk_rationale: Optional[str] = Field(None, max_length=5000)

    # Completeness Checker & QA Decision Support
    completeness_check: Optional[CompletenessCheckSchema] = None
    qa_assessment: Optional[Dict[str, Any]] = None
    qa_review_status: Literal["pending_qa_review", "qa_reviewed", "qa_overridden"] = "pending_qa_review"
    qa_reviewer_severity: Optional[Literal["Minor", "Major", "Critical"]] = None
    qa_override_reason: Optional[str] = Field(None, max_length=2000)

    @field_validator("risk_severity", mode="before")
    @classmethod
    def _normalize_risk_severity(cls, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if isinstance(value, str):
            mapped = _ALLOWED_RISK_SEVERITIES.get(value.strip().lower())
            if mapped:
                return mapped
        return value

    @field_validator("qa_reviewer_severity", mode="before")
    @classmethod
    def _normalize_reviewer_severity(cls, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if isinstance(value, str):
            mapped = _ALLOWED_REVIEWER_SEVERITIES.get(value.strip().lower())
            if mapped:
                return mapped
        return value

    @field_validator(
        "complaint_source",
        "customer_name",
        "product_strength_grade",
        "batch_lot_number",
        "quantity_unit",
        "complaint_type",
        "initial_severity",
        "priority",
        "recommended_action",
        "risk_rationale",
        "qa_override_reason",
        mode="before",
    )
    @classmethod
    def _empty_str_to_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def _normalize_dates_and_validate_qa_override(self):
        warnings: Dict[str, str] = {}
        for field_name in ("manufacturing_date", "expiry_date", "complaint_date"):
            raw_val = getattr(self, field_name)
            normalized, warning = normalize_date_value(raw_val)
            setattr(self, field_name, normalized)
            if warning:
                warnings[field_name] = warning
        self._date_warnings = warnings or None

        if self.qa_reviewer_severity is not None:
            if not self.qa_override_reason or not self.qa_override_reason.strip():
                raise ValueError("qa_override_reason is required and must be non-empty when qa_reviewer_severity is supplied.")
            if self.qa_review_status == "pending_qa_review":
                self.qa_review_status = "qa_overridden"
        elif self.qa_review_status == "qa_overridden":
            raise ValueError("qa_reviewer_severity is required when qa_review_status is 'qa_overridden'.")

        return self

    @property
    def date_warnings(self) -> Optional[Dict[str, str]]:
        return getattr(self, "_date_warnings", None)


class ComplaintResponse(BaseModel):
    """Response schema matching persisted Complaint rows."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    status: str
    dedup_hash: Optional[str] = None

    complaint_source: Optional[str] = None
    customer_name: Optional[str] = None

    product_name: Optional[str] = None
    product_strength_grade: Optional[str] = None
    batch_lot_number: Optional[str] = None
    manufacturing_date: Optional[str] = None
    expiry_date: Optional[str] = None
    quantity_affected: Optional[float] = None
    quantity_unit: Optional[str] = None

    complaint_type: Optional[str] = None
    complaint_date: Optional[str] = None
    complaint_description: Optional[str] = None

    initial_severity: Optional[str] = None
    priority: Optional[str] = None

    risk_severity: Optional[str] = None
    recommended_action: Optional[str] = None
    risk_rationale: Optional[str] = None

    completeness_check: Optional[CompletenessCheckSchema] = None
    date_warnings: Optional[Dict[str, str]] = None
    qa_assessment: Optional[Dict[str, Any]] = None
    qa_review_status: str = "pending_qa_review"
    qa_reviewer_severity: Optional[str] = None
    qa_override_reason: Optional[str] = None
    is_synthetic: bool = False
    synthetic_record_id: Optional[str] = None

    @computed_field
    @property
    def effective_severity(self) -> Optional[str]:
        """Authoritative severity: reviewer override if present, otherwise preliminary AI/QA severity."""
        return self.qa_reviewer_severity if self.qa_reviewer_severity is not None else self.risk_severity


class QAReviewUpdate(BaseModel):
    """
    Validated payload for dedicated human QA review / severity override updates.
    Never modifies the original preliminary risk_severity or qa_assessment.
    """
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    qa_review_status: Literal["pending_qa_review", "qa_reviewed", "qa_overridden"]
    qa_reviewer_severity: Optional[Literal["Minor", "Major", "Critical"]] = None
    qa_override_reason: Optional[str] = Field(None, max_length=2000)

    @field_validator("qa_reviewer_severity", mode="before")
    @classmethod
    def _normalize_reviewer_severity(cls, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if isinstance(value, str):
            mapped = _ALLOWED_REVIEWER_SEVERITIES.get(value.strip().lower())
            if mapped:
                return mapped
        return value

    @field_validator("qa_override_reason", mode="before")
    @classmethod
    def _empty_reason_to_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def _validate_override_rules(self):
        if self.qa_reviewer_severity is not None:
            if not self.qa_override_reason or not self.qa_override_reason.strip():
                raise ValueError("qa_override_reason is required and must be non-empty when qa_reviewer_severity is supplied.")
            if self.qa_review_status != "qa_overridden":
                self.qa_review_status = "qa_overridden"
        elif self.qa_review_status == "qa_overridden":
            raise ValueError("qa_reviewer_severity is required when qa_review_status is 'qa_overridden'.")
        return self


# Backward-compatible alias for any callers importing ComplaintRecordSchema
ComplaintRecordSchema = ComplaintResponse


class ComplaintListResponse(BaseModel):
    items: List[ComplaintResponse]
    total: int
    limit: int
    offset: int


class ComplaintAuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    complaint_id: UUID
    field_name: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    changed_at: datetime
    actor: str


class SemanticSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(..., min_length=2, max_length=1000)
    top_k: int = Field(10, ge=1, le=50)
    model_name: Optional[str] = Field(None, max_length=150)
    model_version: Optional[str] = Field(None, max_length=64)
    product_name: Optional[str] = Field(None, max_length=255)
    batch_lot_number: Optional[str] = Field(None, max_length=100)
    status: Optional[Literal["draft", "saved"]] = None
    include_synthetic: bool = True


class SemanticSearchResultItem(BaseModel):
    complaint_id: UUID
    similarity_score: float
    product_name: Optional[str] = None
    batch_lot_number: Optional[str] = None
    complaint_type: Optional[str] = None
    risk_severity: Optional[str] = None
    effective_severity: Optional[str] = None
    complaint_description: Optional[str] = None
    is_synthetic: bool = False
    synthetic_record_id: Optional[str] = None
    model_name: str
    model_version: str


class SemanticSearchResponse(BaseModel):
    results: List[SemanticSearchResultItem]
    total_returned: int
    model_name: str
    model_version: str
    vector_dimension: int
    latency_ms: float
