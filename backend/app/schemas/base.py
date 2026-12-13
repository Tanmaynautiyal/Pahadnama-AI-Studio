"""Shared base schemas."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ORMBase(BaseModel):
    """Base for schemas read from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


class TimestampedSchema(ORMBase):
    created_at: datetime
    updated_at: datetime
