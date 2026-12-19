"""Phase 1 core geospatial tables: road_segments, assets, incidents, reports.

Revision ID: 0001_phase1_core
Revises:
Create Date: 2026-12-17 09:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from geoalchemy2 import Geometry

revision: str = "0001_phase1_core"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _geom_col(geom_type: str, is_pg: bool):
    if is_pg:
        return Geometry(geometry_type=geom_type, srid=4326, spatial_index=False)
    return sa.Text()


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "road_segments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("osm_way_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=True),
        sa.Column("highway_type", sa.String(length=64), nullable=False),
        sa.Column("surface", sa.String(length=64), nullable=True),
        sa.Column("lanes", sa.Integer(), nullable=True),
        sa.Column("oneway", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("maxspeed", sa.String(length=32), nullable=True),
        sa.Column("length_meters", sa.Float(), nullable=True),
        sa.Column("accessibility_status", sa.String(length=32), nullable=False, server_default="UNKNOWN"),
        sa.Column("geometry", _geom_col("LINESTRING", is_pg), nullable=False),
        sa.Column("geojson_coords", sa.JSON(), nullable=False),
        sa.Column("min_lat", sa.Float(), nullable=False),
        sa.Column("min_lng", sa.Float(), nullable=False),
        sa.Column("max_lat", sa.Float(), nullable=False),
        sa.Column("max_lng", sa.Float(), nullable=False),
        sa.Column("data_source", sa.String(length=128), nullable=False),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("raw_tags", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_road_segments_osm_way_id", "road_segments", ["osm_way_id"], unique=True)
    op.create_index("ix_road_segments_highway_type", "road_segments", ["highway_type"])
    op.create_index("ix_road_segments_accessibility_status", "road_segments", ["accessibility_status"])
    op.create_index("ix_road_segments_bbox", "road_segments", ["min_lat", "max_lat", "min_lng", "max_lng"])
    if is_pg:
        op.execute("CREATE INDEX idx_road_segments_geometry ON road_segments USING GIST (geometry)")

    op.create_table(
        "assets",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("osm_id", sa.BigInteger(), nullable=True),
        sa.Column("osm_type", sa.String(length=16), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("geometry", _geom_col("POINT", is_pg), nullable=False),
        sa.Column("exposure_status", sa.String(length=32), nullable=False, server_default="INSUFFICIENT_INFO"),
        sa.Column("data_source", sa.String(length=128), nullable=False),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("raw_tags", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("osm_type", "osm_id", name="uq_assets_osm_type_id"),
    )
    op.create_index("ix_assets_osm_id", "assets", ["osm_id"])
    op.create_index("ix_assets_category", "assets", ["category"])
    op.create_index("ix_assets_exposure_status", "assets", ["exposure_status"])
    op.create_index("ix_assets_coords", "assets", ["latitude", "longitude"])
    if is_pg:
        op.execute("CREATE INDEX idx_assets_geometry ON assets USING GIST (geometry)")

    op.create_table(
        "incidents",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("incident_code", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("severity", sa.String(length=32), nullable=False, server_default="UNKNOWN"),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="UNVERIFIED"),
        sa.Column("priority_level", sa.String(length=32), nullable=False, server_default="MEDIUM"),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("geometry", _geom_col("POINT", is_pg), nullable=False),
        sa.Column("locality", sa.String(length=120), nullable=False),
        sa.Column(
            "road_segment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("road_segments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("report_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verification_notes", sa.Text(), nullable=True),
        sa.Column("data_source", sa.String(length=128), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_incidents_incident_code", "incidents", ["incident_code"], unique=True)
    op.create_index("ix_incidents_severity", "incidents", ["severity"])
    op.create_index("ix_incidents_verification_status", "incidents", ["verification_status"])
    op.create_index("ix_incidents_priority_level", "incidents", ["priority_level"])
    op.create_index("ix_incidents_last_observed_at", "incidents", ["last_observed_at"])
    op.create_index("ix_incidents_is_demo", "incidents", ["is_demo"])
    if is_pg:
        op.execute("CREATE INDEX idx_incidents_geometry ON incidents USING GIST (geometry)")

    op.create_table(
        "reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tracking_code", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("reported_severity", sa.String(length=32), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("geometry", _geom_col("POINT", is_pg), nullable=False),
        sa.Column("locality", sa.String(length=120), nullable=False),
        sa.Column(
            "road_segment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("road_segments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "incident_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("incidents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="UNVERIFIED"),
        sa.Column("reporter_label", sa.String(length=120), nullable=True),
        sa.Column("data_source", sa.String(length=128), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_reports_tracking_code", "reports", ["tracking_code"], unique=True)
    op.create_index("ix_reports_observed_at", "reports", ["observed_at"])
    op.create_index("ix_reports_verification_status", "reports", ["verification_status"])
    op.create_index("ix_reports_is_demo", "reports", ["is_demo"])
    if is_pg:
        op.execute("CREATE INDEX idx_reports_geometry ON reports USING GIST (geometry)")


def downgrade() -> None:
    op.drop_table("reports")
    op.drop_table("incidents")
    op.drop_table("assets")
    op.drop_table("road_segments")
