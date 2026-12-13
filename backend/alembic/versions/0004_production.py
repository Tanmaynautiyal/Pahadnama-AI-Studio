"""Media provenance and durable video queue."""

import sqlalchemy as sa

from alembic import op

revision = "0004_production"
down_revision = "0003_ai"


def upgrade():
    op.add_column("media_assets", sa.Column("provenance", sa.JSON()))
    op.add_column("videos", sa.Column("render_spec", sa.JSON()))
    op.add_column(
        "videos",
        sa.Column("progress", sa.Integer(), server_default="0", nullable=False),
    )
    op.alter_column("videos", "status", type_=sa.String(16))


def downgrade():
    op.execute("UPDATE videos SET status='FAILED' WHERE status='CANCELLED'")
    op.drop_column("videos", "progress")
    op.drop_column("videos", "render_spec")
    op.drop_column("media_assets", "provenance")
