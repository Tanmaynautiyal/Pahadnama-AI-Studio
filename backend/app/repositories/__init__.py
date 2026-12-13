"""Repository registry — one subclass per model; add entity-specific queries here."""
from datetime import UTC, datetime

from sqlalchemy import select

from app.models import (
    GenerationJob,
    MediaAsset,
    RefreshToken,
    ResearchSource,
    ScheduledPost,
    Script,
    SocialAccount,
    Topic,
    User,
    Video,
)
from app.repositories.base import BaseRepository

__all__ = [
    "GenerationJobRepository",
    "MediaAssetRepository",
    "RefreshTokenRepository",
    "ResearchSourceRepository",
    "ScheduledPostRepository",
    "ScriptRepository",
    "SocialAccountRepository",
    "TopicRepository",
    "UserRepository",
    "VideoRepository",
]


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email.lower().strip())
        return (await self.session.execute(stmt)).scalar_one_or_none()


class TopicRepository(BaseRepository[Topic]):
    model = Topic


class ResearchSourceRepository(BaseRepository[ResearchSource]):
    model = ResearchSource


class ScriptRepository(BaseRepository[Script]):
    model = Script


class MediaAssetRepository(BaseRepository[MediaAsset]):
    model = MediaAsset


class VideoRepository(BaseRepository[Video]):
    model = Video


class ScheduledPostRepository(BaseRepository[ScheduledPost]):
    model = ScheduledPost


class SocialAccountRepository(BaseRepository[SocialAccount]):
    model = SocialAccount


class GenerationJobRepository(BaseRepository[GenerationJob]):
    model = GenerationJob


class RefreshTokenRepository(BaseRepository[RefreshToken]):
    """Refresh-token sessions: lookup by hash, revoke, revoke-all-for-user."""

    model = RefreshToken

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def revoke(self, token: RefreshToken) -> None:
        if token.revoked_at is None:
            token.revoked_at = datetime.now(UTC)
            await self.session.flush()

    async def revoke_all_for_user(self, user_id: int) -> int:
        """Revoke every active session for a user. Returns count revoked."""
        stmt = select(RefreshToken).where(
            RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
        )
        tokens = list((await self.session.execute(stmt)).scalars().all())
        now = datetime.now(UTC)
        for token in tokens:
            token.revoked_at = now
        if tokens:
            await self.session.flush()
        return len(tokens)
