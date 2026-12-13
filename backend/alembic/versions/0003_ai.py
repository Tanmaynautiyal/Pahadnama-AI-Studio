"""Private provider settings, usage, attributed drafts and reviewed research."""

import sqlalchemy as sa

from alembic import op
from app.models.ai import Attempt, Draft, Preferences

revision = "0003_ai"
down_revision = "0002_refresh_tokens"


def upgrade():
    op.add_column(
        "research_sources",
        sa.Column("subject", sa.String(), server_default="culture", nullable=False),
    )
    op.add_column("research_sources", sa.Column("publication_date", sa.Date()))
    op.add_column(
        "research_sources",
        sa.Column(
            "verification", sa.String(), server_default="pending", nullable=False
        ),
    )
    op.add_column(
        "research_sources",
        sa.Column(
            "classification", sa.String(), server_default="uncertain", nullable=False
        ),
    )
    op.add_column("research_sources", sa.Column("reviewer_id", sa.Integer()))
    for table in (Preferences, Attempt, Draft):
        table.__table__.create(op.get_bind())


def downgrade():
    for table in (Draft, Attempt, Preferences):
        table.__table__.drop(op.get_bind())
    for field in (
        "subject",
        "publication_date",
        "verification",
        "classification",
        "reviewer_id",
    ):
        op.drop_column("research_sources", field)
