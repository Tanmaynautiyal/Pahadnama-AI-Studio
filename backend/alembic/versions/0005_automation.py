"""Persistent schedules, idempotency ledger and account grants."""

from alembic import op
from app.models.automation import Connection, Consent, Delivery, Routine, Run

revision = "0005_automation"
down_revision = "0004_production"
tables = (Routine, Run, Consent, Connection, Delivery)


def upgrade():
    for cls in tables:
        cls.__table__.create(op.get_bind())


def downgrade():
    for cls in reversed(tables):
        cls.__table__.drop(op.get_bind())
