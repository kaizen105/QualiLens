import json
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, JSON, String, UUID
from sqlalchemy.orm import declarative_base
from sqlalchemy.types import TypeDecorator

Base = declarative_base()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class EmbeddingVector(TypeDecorator):
    """
    Cross-dialect vector column: uses pgvector Vector(dim) on PostgreSQL and JSON on SQLite
    so unit tests run cleanly without requiring pgvector on SQLite.
    """
    impl = JSON
    cache_ok = True

    class comparator_factory(TypeDecorator.Comparator):
        """Expose pgvector distance operators on the TypeDecorator comparator."""

        def l2_distance(self, other):
            return self.op("<->", return_type=Float)(other)

        def max_inner_product(self, other):
            return self.op("<#>", return_type=Float)(other)

        def cosine_distance(self, other):
            return self.op("<=>", return_type=Float)(other)

        def l1_distance(self, other):
            return self.op("<+>", return_type=Float)(other)

    def __init__(self, dim: int = 384) -> None:
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(self.dim))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        vec = [float(x) for x in value]
        if dialect.name == "postgresql":
            return vec
        return vec

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, str):
            return [float(x) for x in json.loads(value)]
        return [float(x) for x in value]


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
        Index("ix_complaints_is_synthetic", "is_synthetic"),
        Index("uq_complaints_synthetic_record_id", "synthetic_record_id", unique=True),
    )

    # --- Meta ---
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at = Column(DateTime, default=_utc_now)
    updated_at = Column(DateTime, default=_utc_now, onupdate=_utc_now)
    status = Column(String, default="draft", nullable=False)
    dedup_hash = Column(String(64), nullable=True)
    is_synthetic = Column(Boolean, nullable=False, default=False, server_default=sa.false())
    synthetic_record_id = Column(String(64), nullable=True)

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

    # --- Completeness, Date Parse Warnings & QA Decision Support ---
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


class ComplaintEmbedding(Base):
    """
    Separate vector storage table keyed by (complaint_id, model_name, model_version)
    so incompatible embeddings from different models/revisions are never mixed.
    """
    __tablename__ = "complaint_embeddings"
    __table_args__ = (
        Index(
            "uq_complaint_embeddings_complaint_model",
            "complaint_id",
            "model_name",
            "model_version",
            unique=True,
        ),
        Index("ix_complaint_embeddings_model", "model_name", "model_version"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    complaint_id = Column(
        UUID(as_uuid=True),
        ForeignKey("complaints.id", ondelete="CASCADE"),
        nullable=False,
    )
    model_name = Column(String(150), nullable=False)
    model_version = Column(String(64), nullable=False)
    vector_dimension = Column(Integer, nullable=False)
    text_hash = Column(String(64), nullable=False)
    embedding = Column(EmbeddingVector(384), nullable=False)
    created_at = Column(DateTime, default=_utc_now, nullable=False)
    updated_at = Column(DateTime, default=_utc_now, onupdate=_utc_now, nullable=False)


class PipelineQuarantineRecord(Base):
    """Stores synthetic/batch records rejected during pipeline validation with explicit reasons."""
    __tablename__ = "pipeline_quarantine_records"
    __table_args__ = (
        Index("ix_pipeline_quarantine_run_id", "run_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id = Column(String(64), nullable=False)
    synthetic_record_id = Column(String(64), nullable=True)
    rejection_reason = Column(String(255), nullable=False)
    raw_payload = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=_utc_now, nullable=False)


class PipelineRunMetric(Base):
    """Records per-run operational and evaluation metrics for Dagster batch jobs."""
    __tablename__ = "pipeline_run_metrics"
    __table_args__ = (
        Index("ix_pipeline_run_metrics_run_id", "run_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id = Column(String(64), nullable=False)
    job_name = Column(String(100), nullable=False)
    status = Column(String(32), nullable=False)
    generated_count = Column(Integer, nullable=False, default=0)
    accepted_count = Column(Integer, nullable=False, default=0)
    quarantined_count = Column(Integer, nullable=False, default=0)
    duplicate_count = Column(Integer, nullable=False, default=0)
    loaded_count = Column(Integer, nullable=False, default=0)
    embedded_count = Column(Integer, nullable=False, default=0)
    failed_embeddings = Column(Integer, nullable=False, default=0)
    duration_seconds = Column(Float, nullable=False, default=0.0)
    eval_metrics = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=_utc_now, nullable=False)
