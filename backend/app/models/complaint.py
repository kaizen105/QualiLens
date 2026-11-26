import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Float, ForeignKey, Index, JSON, String, UUID
from sqlalchemy.orm import declarative_base

Base = declarative_base()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Complaint(Base):
    """
    SQLAlchemy ORM Model representing a single Customer Complaint.
    Dates are stored as normalized strings ('YYYY-MM-DD', 'YYYY-MM', or preserved raw text)
    so month-level and non-standard date text from QA documents are never fabricated or lost.
    """
    __tablename__ = "complaints"
    __table_args__ = (
        Index("ix_complaints_product_name", "product_name"),
        Index("ix_complaints_batch_lot_number", "batch_lot_number"),
        Index("ix_complaints_status", "status"),
        Index("ix_complaints_created_at", "created_at"),
        Index("uq_complaints_dedup_hash", "dedup_hash", unique=True),
    )

    # --- Meta ---
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at = Column(DateTime, default=_utc_now)
    updated_at = Column(DateTime, default=_utc_now, onupdate=_utc_now)
    status = Column(String, default="draft", nullable=False)
    dedup_hash = Column(String(64), nullable=True)

    # --- Section 1: Origin & Customer Details ---
    complaint_source = Column(String, nullable=True)
    customer_name = Column(String, nullable=True)

    # --- Section 2: Product & Batch Identification ---
    product_name = Column(String, nullable=True)
    product_strength_grade = Column(String, nullable=True)
    batch_lot_number = Column(String, nullable=True)

    manufacturing_date = Column(String, nullable=True)
    expiry_date = Column(String, nullable=True)

    quantity_affected = Column(Float, nullable=True)
    quantity_unit = Column(String, nullable=True)

    # --- Section 3: Complaint Details ---
    complaint_type = Column(String, nullable=True)
    complaint_date = Column(String, nullable=True)
    complaint_description = Column(String, nullable=True)

    # --- Section 4: Initial Assessment & Priority ---
    initial_severity = Column(String, nullable=True)
    priority = Column(String, nullable=True)

    # --- AI Co-Pilot Risk Assessment ---
    risk_severity = Column(String, nullable=True)
    recommended_action = Column(String, nullable=True)
    risk_rationale = Column(String, nullable=True)

    # --- Completeness, Date Warnings & QA Decision Support ---
    completeness_check = Column(JSON, nullable=True)
    date_warnings = Column(JSON, nullable=True)
    qa_assessment = Column(JSON, nullable=True)
    qa_review_status = Column(String(50), nullable=False, default="pending_qa_review")
    qa_reviewer_severity = Column(String(50), nullable=True)
    qa_override_reason = Column(String, nullable=True)


class ComplaintAuditLog(Base):
    """
    Append-only audit log recording system record-creation and field-change events.

    Note: Records system-level persistence events (actor='system' until user auth is
    implemented). Does NOT represent human QA approval or 21 CFR Part 11 electronic signatures.
    """
    __tablename__ = "complaint_audit_logs"
    __table_args__ = (
        Index("ix_complaint_audit_logs_complaint_id", "complaint_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    complaint_id = Column(
        UUID(as_uuid=True),
        ForeignKey("complaints.id", ondelete="CASCADE"),
        nullable=False,
    )
    field_name = Column(String(100), nullable=False)
    old_value = Column(String, nullable=True)
    new_value = Column(String, nullable=True)
    changed_at = Column(DateTime, default=_utc_now, nullable=False)
    actor = Column(String(100), default="system", nullable=False)
