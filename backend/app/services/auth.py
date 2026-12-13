"""Authentication service: register, login, refresh (rotating), logout.

Refresh tokens are opaque 256-bit secrets stored only as SHA-256 digests.
Each refresh mints a new token and revokes the old one (rotation); reuse of
a revoked token revokes the whole family — the standard detection for token
theft.
"""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictError, PermissionDeniedError, ValidationAppError
from app.core.security import (
    create_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.repositories import RefreshTokenRepository, UserRepository
from app.schemas.auth import TokenPair


class AuthService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> None:
        self.users = UserRepository(session)
        self.tokens = RefreshTokenRepository(session)
        self.user_agent = user_agent
        self.ip_address = ip_address

    # -- helpers -----------------------------------------------------------

    @staticmethod
    def _hash_token(raw: str) -> str:
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _new_refresh_token(self, user: User) -> tuple[RefreshToken, str]:
        """Create an unrevoked refresh-token row; return (row, raw_token)."""
        raw = secrets.token_urlsafe(48)  # ~288 bits of entropy
        row = RefreshToken(
            token_hash=self._hash_token(raw),
            user_id=user.id,
            expires_at=datetime.now(UTC)
            + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            user_agent=self.user_agent,
            ip_address=self.ip_address,
        )
        return row, raw

    async def _issue_token_pair(self, user: User) -> TokenPair:
        row, raw_refresh = self._new_refresh_token(user)
        self.tokens.session.add(row)
        await self.tokens.session.flush()
        access, _expires_at = create_access_token(
            user_id=user.id, role=user.role.value, token_version=settings.TOKEN_VERSION
        )
        return TokenPair(
            access_token=access,
            refresh_token=raw_refresh,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    @staticmethod
    def _ensure_active(user: User) -> None:
        if not user.is_active:
            raise PermissionDeniedError("Account is deactivated")

    # -- flows ---------------------------------------------------------------

    async def register(
        self, *, email: str, password: str, full_name: str
    ) -> tuple[User, TokenPair]:
        existing = await self.users.get_by_email(email)
        if existing is not None:
            raise ConflictError("An account with this email already exists")
        user = await self.users.create(
            email=email.lower().strip(),
            password_hash=hash_password(password),
            full_name=full_name.strip(),
        )
        tokens = await self._issue_token_pair(user)
        await self.users.commit()
        return user, tokens

    async def login(self, *, email: str, password: str) -> tuple[User, TokenPair]:
        user = await self.users.get_by_email(email.lower().strip())
        # Run a dummy verify when the user doesn't exist so response timing
        # does not reveal whether the email is registered.
        if user is None:
            verify_password(password, _DUMMY_HASH)
            raise ValidationAppError("Incorrect email or password")
        self._ensure_active(user)
        if not verify_password(password, user.password_hash):
            raise ValidationAppError("Incorrect email or password")
        if needs_rehash(user.password_hash):  # transparent parameter upgrade
            user.password_hash = hash_password(password)
        user.last_login_at = datetime.now(UTC)
        tokens = await self._issue_token_pair(user)
        await self.users.commit()
        return user, tokens

    async def refresh(self, raw_token: str) -> tuple[User, TokenPair]:
        """Rotate: consume the presented token, mint a new pair.

        Reuse of a revoked token is treated as theft — revoke every session
        the user still has.
        """
        row = await self.tokens.get_by_hash(self._hash_token(raw_token))
        if row is None:
            raise ValidationAppError("Invalid refresh token")
        if row.revoked_at is not None:
            await self.tokens.revoke_all_for_user(row.user_id)
            await self.tokens.commit()
            raise ValidationAppError("Refresh token already used — all sessions revoked")
        if row.expires_at <= datetime.now(UTC):
            raise ValidationAppError("Refresh token has expired")

        user = await self.users.get(row.user_id)
        if user is None or not user.is_active:
            raise PermissionDeniedError("Account is deactivated")

        # Rotate: revoke old, link to its replacement for audit trail.
        row.revoked_at = datetime.now(UTC)
        new_row, raw_refresh = self._new_refresh_token(user)
        self.tokens.session.add(new_row)
        await self.tokens.session.flush()
        row.replaced_by_id = new_row.id

        access, _ = create_access_token(
            user_id=user.id, role=user.role.value, token_version=settings.TOKEN_VERSION
        )
        await self.tokens.commit()
        return user, TokenPair(
            access_token=access,
            refresh_token=raw_refresh,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    async def logout(self, raw_token: str) -> None:
        """Revoke the presented refresh token (idempotent)."""
        row = await self.tokens.get_by_hash(self._hash_token(raw_token))
        if row is not None and row.revoked_at is None:
            await self.tokens.revoke(row)
            await self.tokens.commit()

    async def logout_all(self, user: User) -> int:
        """Revoke all of a user's sessions (e.g. "sign out everywhere")."""
        count = await self.tokens.revoke_all_for_user(user.id)
        await self.tokens.commit()
        return count


# Constant hash of an unguessable string, used only to equalize login timing
# for unknown emails.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(24))
