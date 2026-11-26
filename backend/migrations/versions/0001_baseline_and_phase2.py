"""baseline and phase2 schema

Revision ID: 0001_baseline_phase2
Revises:
Create Date: 2026-11-27

"""
from collections import defaultdict
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.services.dedup import compute_dedup_hash, normalize_date_value

# revision identifiers, used by Alembic.
revision: str = "0001_baseline_phase2"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ensure_index(inspector: sa.Inspector, table_name: str, index_name: str, columns: list[str], unique: bool = False) -> None:
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name not in existing:
        op.create_index(index_name, table_name, columns, unique=unique)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("complaints"):
        op.create_table(
            "complaints",
            sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.Column("status", sa.String(), nullable=False, server_default="draft"),
            sa.Column("dedup_hash", sa.String(length=64), nullable=True),
            sa.Column("complaint_source", sa.String(), nullable=True),
            sa.Column("customer_name", sa.String(), nullable=True),
            sa.Column("product_name", sa.String(), nullable=True),
            sa.Column("product_strength_grade", sa.String(), nullable=True),
            sa.Column("batch_lot_number", sa.String(), nullable=True),
            sa.Column("manufacturing_date", sa.String(), nullable=True),
            sa.Column("expiry_date", sa.String(), nullable=True),
            sa.Column("quantity_affected", sa.Float(), nullable=True),
            sa.Column("quantity_unit", sa.String(), nullable=True),
            sa.Column("complaint_type", sa.String(), nullable=True),
            sa.Column("complaint_date", sa.String(), nullable=True),
            sa.Column("complaint_description", sa.String(), nullable=True),
            sa.Column("initial_severity", sa.String(), nullable=True),
            sa.Column("priority", sa.String(), nullable=True),
            sa.Column("risk_severity", sa.String(), nullable=True),
            sa.Column("recommended_action", sa.String(), nullable=True),
            sa.Column("risk_rationale", sa.String(), nullable=True),
            sa.Column("completeness_check", sa.JSON(), nullable=True),
            sa.Column("date_warnings", sa.JSON(), nullable=True),
        )
    else:
        existing_cols = {c["name"] for c in inspector.get_columns("complaints")}
        if "dedup_hash" not in existing_cols:
            op.add_column("complaints", sa.Column("dedup_hash", sa.String(length=64), nullable=True))
        if "date_warnings" not in existing_cols:
            op.add_column("complaints", sa.Column("date_warnings", sa.JSON(), nullable=True))

        # Backfill dedup_hash and halt loudly if existing duplicates are detected
        rows = bind.execute(
            sa.text(
                "SELECT id, product_name, batch_lot_number, customer_name, "
                "complaint_source, complaint_date, complaint_description "
                "FROM complaints"
            )
        ).mappings().all()

        hash_groups: dict[str, list[dict]] = defaultdict(list)
        computed_updates: list[tuple[str, object]] = []
        for row in rows:
            norm_cdate, _ = normalize_date_value(row["complaint_date"])
            d_hash = compute_dedup_hash(
                product_name=row["product_name"],
                batch_lot_number=row["batch_lot_number"],
                customer_name=row["customer_name"],
                complaint_source=row["complaint_source"],
                complaint_date=norm_cdate,
                complaint_description=row["complaint_description"],
            )
            if d_hash is not None:
                hash_groups[d_hash].append(dict(row))
                computed_updates.append((d_hash, row["id"]))

        duplicates = {h: items for h, items in hash_groups.items() if len(items) > 1}
        if duplicates:
            details = []
            for h, items in duplicates.items():
                ids = [str(item["id"]) for item in items]
                sample_prod = items[0].get("product_name")
                sample_batch = items[0].get("batch_lot_number")
                details.append(
                    f"dedup_hash={h} (product={sample_prod!r}, batch={sample_batch!r}): ids={ids}"
                )
            raise RuntimeError(
                "Migration aborted: duplicate complaint records already exist in 'complaints'. "
                "Resolve or archive duplicates manually before applying unique deduplication constraint:\n"
                + "\n".join(details)
            )

        for d_hash, row_id in computed_updates:
            bind.execute(
                sa.text("UPDATE complaints SET dedup_hash = :h WHERE id = :id"),
                {"h": d_hash, "id": row_id},
            )

    # Refresh inspector after table/column creation
    inspector = sa.inspect(bind)
    _ensure_index(inspector, "complaints", "ix_complaints_product_name", ["product_name"])
    _ensure_index(inspector, "complaints", "ix_complaints_batch_lot_number", ["batch_lot_number"])
    _ensure_index(inspector, "complaints", "ix_complaints_status", ["status"])
    _ensure_index(inspector, "complaints", "ix_complaints_created_at", ["created_at"])
    _ensure_index(inspector, "complaints", "uq_complaints_dedup_hash", ["dedup_hash"], unique=True)

    if not inspector.has_table("complaint_audit_logs"):
        op.create_table(
            "complaint_audit_logs",
            sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "complaint_id",
                sa.UUID(as_uuid=True),
                sa.ForeignKey("complaints.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("field_name", sa.String(length=100), nullable=False),
            sa.Column("old_value", sa.String(), nullable=True),
            sa.Column("new_value", sa.String(), nullable=True),
            sa.Column("changed_at", sa.DateTime(), nullable=False),
            sa.Column("actor", sa.String(length=100), nullable=False, server_default="system"),
        )

    inspector = sa.inspect(bind)
    _ensure_index(
        inspector,
        "complaint_audit_logs",
        "ix_complaint_audit_logs_complaint_id",
        ["complaint_id"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("complaint_audit_logs"):
        op.drop_table("complaint_audit_logs")

    if inspector.has_table("complaints"):
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("complaints")}
        for idx_name in (
            "uq_complaints_dedup_hash",
            "ix_complaints_created_at",
            "ix_complaints_status",
            "ix_complaints_batch_lot_number",
            "ix_complaints_product_name",
        ):
            if idx_name in existing_indexes:
                op.drop_index(idx_name, table_name="complaints")
