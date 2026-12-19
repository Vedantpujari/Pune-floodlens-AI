"""Phase 3: model_predictions table and perceptual hash/histogram columns on report_media.

Revision ID: 0003_phase3_ai
Revises: 0002_phase2_auth_media
Create Date: 2026-12-17 10:05:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_phase3_ai"
down_revision: Union[str, None] = "0002_phase2_auth_media"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "model_predictions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "report_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("reports.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "media_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("report_media.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("predicted_category", sa.String(length=64), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("class_probabilities", sa.JSON(), nullable=False),
        sa.Column("preprocessing_summary", sa.JSON(), nullable=False),
        sa.Column("human_verified_label", sa.String(length=64), nullable=True),
        sa.Column(
            "human_verified_by_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("human_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("human_review_notes", sa.Text(), nullable=True),
        sa.Column("disclaimer", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_model_predictions_report_id", "model_predictions", ["report_id"])
    op.create_index("ix_model_predictions_media_id", "model_predictions", ["media_id"])
    op.create_index("ix_model_predictions_model_version", "model_predictions", ["model_version"])
    op.create_index("ix_model_predictions_predicted_category", "model_predictions", ["predicted_category"])
    op.create_index("ix_model_predictions_human_verified_label", "model_predictions", ["human_verified_label"])

    with op.batch_alter_table("report_media") as batch_op:
        batch_op.add_column(sa.Column("phash", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("color_histogram", sa.JSON(), nullable=True))
        batch_op.create_index("ix_report_media_phash", ["phash"])


def downgrade() -> None:
    with op.batch_alter_table("report_media") as batch_op:
        batch_op.drop_index("ix_report_media_phash")
        batch_op.drop_column("color_histogram")
        batch_op.drop_column("phash")

    op.drop_table("model_predictions")
