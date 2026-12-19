"""Phase 5: inspections table for field worker task management.

Revision ID: 0005_phase5_inspections
Revises: 0004_phase4_risk
Create Date: 2026-12-17 11:10:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_phase5_inspections"
down_revision: Union[str, None] = "0004_phase4_risk"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "inspections",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("inspection_code", sa.String(length=32), nullable=False),
        sa.Column(
            "incident_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("incidents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "road_segment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("road_segments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_to_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_by_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ASSIGNED"),
        sa.Column("priority", sa.String(length=32), nullable=False, server_default="MEDIUM"),
        sa.Column("inspection_notes", sa.Text(), nullable=True),
        sa.Column("outcome_verification_status", sa.String(length=32), nullable=True),
        sa.Column("outcome_road_accessibility", sa.String(length=32), nullable=True),
        sa.Column("evidence_storage_key", sa.String(length=255), nullable=True),
        sa.Column("evidence_content_type", sa.String(length=64), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_inspections_inspection_code", "inspections", ["inspection_code"], unique=True)
    op.create_index("ix_inspections_incident_id", "inspections", ["incident_id"])
    op.create_index("ix_inspections_assigned_to_id", "inspections", ["assigned_to_id"])
    op.create_index("ix_inspections_status", "inspections", ["status"])


def downgrade() -> None:
    op.drop_table("inspections")
