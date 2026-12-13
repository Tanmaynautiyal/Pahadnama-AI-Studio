"""Opt-in daily batch, claimed once per account and India calendar day."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import AsyncSessionLocal
from app.core.exceptions import AppError, RateLimitError
from app.models.ai import Preferences
from app.models.enums import UserRole
from app.models.research_source import ResearchSource
from app.models.user import User
from app.services.editorial import compose

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))


async def batch(now):
    if now.hour < 7:
        return
    day = now.date().isoformat()
    async with AsyncSessionLocal() as db:
        users = list(
            await db.scalars(
                select(Preferences.user_id)
                .join(User)
                .where(
                    Preferences.daily,
                    User.is_active,
                    User.role.in_([UserRole.ADMIN, UserRole.EDITOR]),
                    Preferences.last_day.is_distinct_from(day),
                )
            )
        )
    for uid in users:
        async with AsyncSessionLocal() as db:
            source = await db.scalar(
                select(ResearchSource)
                .where(ResearchSource.verification == "verified")
                .order_by(ResearchSource.updated_at.desc())
                .limit(1)
            )
            if not source:
                continue
            claim = await db.execute(
                update(Preferences)
                .where(
                    Preferences.user_id == uid,
                    Preferences.daily,
                    Preferences.last_day.is_distinct_from(day),
                )
                .values(last_day=day)
            )
            await db.commit()
            if not claim.rowcount:
                continue
            sid = source.id
        for language in ("English", "Hindi"):
            for kind in ("topic", "script"):
                async with AsyncSessionLocal() as db:
                    pref = await db.get(Preferences, uid)
                    if not pref or not pref.daily:
                        break
                    source = await db.get(ResearchSource, sid)
                    if not source:
                        break
                    try:
                        await compose(
                            db,
                            pref,
                            source,
                            source.subject,
                            kind,
                            language,
                            primary="openrouter",
                            day=day,
                        )
                    except RateLimitError:
                        break
                    except (AppError, SQLAlchemyError, ValueError) as exc:
                        logger.warning("Daily draft failed (%s)", type(exc).__name__)
                await asyncio.sleep(22)


async def run():
    while True:
        try:
            await batch(datetime.now(IST))
        except Exception as exc:  # noqa: BLE001 - keep scheduler alive across failing batches
            logger.warning("Daily scheduler unavailable (%s)", type(exc).__name__)
        await asyncio.sleep(300)
