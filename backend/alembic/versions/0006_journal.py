"""Approved journal releases and private Meta insight samples."""
from alembic import op
from app.models.journal import Article, Audience, Insight
revision="0006_journal"
down_revision="0005_automation"
tables=(Article, Audience, Insight)

def upgrade():
    for table in tables:
        table.__table__.create(op.get_bind())

def downgrade():
    for table in reversed(tables):
        table.__table__.drop(op.get_bind())

