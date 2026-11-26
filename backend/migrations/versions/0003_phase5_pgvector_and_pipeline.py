"""phase5 pgvector and pipeline tables

Revision ID: 0003_phase5_pgvector_pipeline
Revises: 0002_phase4_qa_grounding
Create Date: 2026-11-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision: str = "0003_phase5_pgvector_pipeline"
down_revision: Union[str, Sequence[str], None] = "0002_phase4_qa_grounding"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ensure_index(inspector: sa.Inspector, table_name: str, index_name: str, columns: list[str], unique: bool = False) -> None:
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name not in existing:
        op.create_index(index_name, table_name, columns, unique=unique)


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    inspector = sa.inspect(bind)
    if inspector.has_table("complaints"):
        existing_cols = {c["name"] for c in inspector.get_columns("complaints")}
        if "is_synthetic" not in existing_cols:
            op.add_column(
                "complaints",
                sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
            )
        if "synthetic_record_id" not in existing_cols:
            op.add_column(
                "complaints",
                sa.Column("synthetic_record_id", sa.String(length=64), nullable=True),
            )
        inspector = sa.inspect(bind)
        _ensure_index(inspector, "complaints", "ix_complaints_is_synthetic", ["is_synthetic"])
        _ensure_index(
            inspector,
            "complaints",
            "uq_complaints_synthetic_record_id",
            ["synthetic_record_id"],
            unique=True,
        )

    if not inspector.has_table("complaint_embeddings"):
        embedding_col_type = Vector(384) if is_pg else sa.JSON()
        op.create_table(
            "complaint_embeddings",
            sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "complaint_id",
                sa.UUID(as_uuid=True),
                sa.ForeignKey("complaints.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("model_name", sa.String(length=150), nullable=False),
            sa.Column("model_version", sa.String(length=64), nullable=False),
            sa.Column("vector_dimension", sa.Integer(), nullable=False),
            sa.Column("text_hash", sa.String(length=64), nullable=False),
            sa.Column("embedding", embedding_col_type, nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )

    inspector = sa.inspect(bind)
    _ensure_index(
        inspector,
        "complaint_embeddings",
        "uq_complaint_embeddings_complaint_model",
        ["complaint_id", "model_name", "model_version"],
        unique=True,
    )
    _ensure_index(
        inspector,
        "complaint_embeddings",
        "ix_complaint_embeddings_model",
        ["model_name", "model_version"],
    )
    if is_pg:
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_complaint_embeddings_hnsw "
            "ON complaint_embeddings USING hnsw (embedding vector_cosine_ops)"
        )

    if not inspector.has_table("pipeline_quarantine_records"):
        op.create_table(
            "pipeline_quarantine_records",
            sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
            sa.Column("run_id", sa.String(length=64), nullable=False),
            sa.Column("synthetic_record_id", sa.String(length=64), nullable=True),
            sa.Column("rejection_reason", sa.String(length=255), nullable=False),
            sa.Column("raw_payload", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
    inspector = sa.inspect(bind)
    _ensure_index(inspector, "pipeline_quarantine_records", "ix_pipeline_quarantine_run_id", ["run_id"])

    if not inspector.has_table("pipeline_run_metrics"):
        op.create_table(
            "pipeline_run_metrics",
            sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
            sa.Column("run_id", sa.String(length=64), nullable=False),
            sa.Column("job_name", sa.String(length=100), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False),
            sa.Column("generated_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("accepted_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("quarantined_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("loaded_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("embedded_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("failed_embeddings", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("duration_seconds", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("eval_metrics", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
    inspector = sa.inspect(bind)
    _ensure_index(inspector, "pipeline_run_metrics", "ix_pipeline_run_metrics_run_id", ["run_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    for table_name in ("pipeline_run_metrics", "pipeline_quarantine_records", "complaint_embeddings"):
        if inspector.has_table(table_name):
            op.drop_table(table_name)

    if inspector.has_table("complaints"):
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("complaints")}
        for idx_name in ("uq_complaints_synthetic_record_id", "ix_complaints_is_synthetic"):
            if idx_name in existing_indexes:
                op.drop_index(idx_name, table_name="complaints")
        existing_cols = {c["name"] for c in inspector.get_columns("complaints")}
        for col_name in ("synthetic_record_id", "is_synthetic"):
            if col_name in existing_cols:
                op.drop_column("complaints", col_name)
