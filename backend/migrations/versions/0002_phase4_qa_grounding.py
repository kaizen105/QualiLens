"""phase4 qa grounding columns

Revision ID: 0002_phase4_qa_grounding
Revises: 0001_baseline_phase2
Create Date: 2026-11-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0002_phase4_qa_grounding"
down_revision: Union[str, Sequence[str], None] = "0001_baseline_phase2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("complaints"):
        return

    existing_cols = {c["name"] for c in inspector.get_columns("complaints")}
    if "qa_assessment" not in existing_cols:
        op.add_column("complaints", sa.Column("qa_assessment", sa.JSON(), nullable=True))
    if "qa_review_status" not in existing_cols:
        op.add_column(
            "complaints",
            sa.Column(
                "qa_review_status",
                sa.String(length=50),
                nullable=False,
                server_default="pending_qa_review",
            ),
        )
    if "qa_reviewer_severity" not in existing_cols:
        op.add_column(
            "complaints",
            sa.Column("qa_reviewer_severity", sa.String(length=50), nullable=True),
        )
    if "qa_override_reason" not in existing_cols:
        op.add_column("complaints", sa.Column("qa_override_reason", sa.String(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("complaints"):
        return

    existing_cols = {c["name"] for c in inspector.get_columns("complaints")}
    for col_name in (
        "qa_override_reason",
        "qa_reviewer_severity",
        "qa_review_status",
        "qa_assessment",
    ):
        if col_name in existing_cols:
            op.drop_column("complaints", col_name)
