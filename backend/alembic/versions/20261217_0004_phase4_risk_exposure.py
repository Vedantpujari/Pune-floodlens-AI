"""Phase 4: risk_assessments and asset_exposures tables.

Revision ID: 0004_phase4_risk
Revises: 0003_phase3_ai
Create Date: 2026-12-17 10:40:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_phase4_risk"
down_revision: Union[str, None] = "0003_phase3_ai"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "risk_assessments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "road_segment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("road_segments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "incident_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("incidents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("risk_score", sa.Float(), nullable=True),
        sa.Column("priority_category", sa.String(length=32), nullable=False, server_default="UNKNOWN"),
        sa.Column("evidence_quality", sa.String(length=32), nullable=False, server_default="INSUFFICIENT_EVIDENCE"),
        sa.Column("contributing_factors", sa.JSON(), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("last_observation_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("disclaimer", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_risk_assessments_road_segment_id", "risk_assessments", ["road_segment_id"])
    op.create_index("ix_risk_assessments_incident_id", "risk_assessments", ["incident_id"])
    op.create_index("ix_risk_assessments_priority_category", "risk_assessments", ["priority_category"])

    op.create_table(
        "asset_exposures",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "asset_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "incident_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("incidents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "nearest_road_segment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("road_segments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("exposure_category", sa.String(length=32), nullable=False, server_default="INSUFFICIENT_INFO"),
        sa.Column("distance_to_incident_meters", sa.Float(), nullable=True),
        sa.Column("affected_access_roads_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("explanation", sa.JSON(), nullable=False),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_asset_exposures_asset_id", "asset_exposures", ["asset_id"])
    op.create_index("ix_asset_exposures_incident_id", "asset_exposures", ["incident_id"])
    op.create_index("ix_asset_exposures_exposure_category", "asset_exposures", ["exposure_category"])


def downgrade() -> None:
    op.drop_table("asset_exposures")
    op.drop_table("risk_assessments")
