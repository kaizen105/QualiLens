from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime, date
from uuid import UUID

class CompletenessCheckSchema(BaseModel):
    """
    Sub-schema representing the output of the completeness checker node.
    Used within the main Complaint schema.
    """
    is_complete: bool = Field(description="True if all critical fields are present.")
    missing_fields: List[str] = Field(default_factory=list, description="List of missing required fields.")
    note: str = Field(description="Explanation of what is missing and why it's needed.")

class ComplaintRecordSchema(BaseModel):
    """
    Pydantic schema representing the complete Complaint Record.
    
    Why use Pydantic?
    Pydantic provides automatic request/response validation for our FastAPI endpoints.
    It guarantees that if a request body claims to be a ComplaintRecord, it actually
    matches these types before our route logic even runs.
    
    Why are fields Optional?
    Similar to the DB model, fields are progressive. The AI may not extract all
    fields from a single user prompt, so most fields must safely default to None.
    Dates are typed as `date` to ensure proper validation on API boundaries.
    """
    # Meta
    id: Optional[UUID] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    status: str = "draft"

    # Section 1: Origin & Customer Details
    complaint_source: Optional[str] = None
    customer_name: Optional[str] = None

    # Section 2: Product & Batch Identification
    product_name: Optional[str] = None
    product_strength_grade: Optional[str] = None
    batch_lot_number: Optional[str] = None
    manufacturing_date: Optional[date] = None
    expiry_date: Optional[date] = None
    quantity_affected: Optional[float] = None
    quantity_unit: Optional[str] = None

    # Section 3: Complaint Details
    complaint_type: Optional[str] = None
    complaint_date: Optional[date] = None
    complaint_description: Optional[str] = None

    # Section 4: Initial Assessment & Priority
    initial_severity: Optional[str] = None
    priority: Optional[str] = None

    # AI Co-Pilot Risk Assessment
    risk_severity: Optional[str] = None
    recommended_action: Optional[str] = None
    risk_rationale: Optional[str] = None

    # Completeness Checker
    completeness_check: Optional[CompletenessCheckSchema] = None

    # Chat Reply (Transient field for the UI to display the copilot's message)
    chat_reply: Optional[str] = None

    class Config:
        # Tells Pydantic to read data from SQLAlchemy ORM objects seamlessly
        from_attributes = True
