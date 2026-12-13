"""Reusable FastAPI security dependencies.

Routes depend on these — never on JWT internals:
    current_user            -> any authenticated user
    require_roles("admin")  -> role-gated guard
"""
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import PermissionDeniedError
from app.core.security import InvalidTokenError, decode_access_token
from app.models.enums import UserRole
from app.models.user import User
from app.repositories import UserRepository

_bearer = HTTPBearer(auto_error=False)


async def current_user_payload(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> dict:
    """Decode the bearer token; raise 401 when missing or invalid."""
    if credentials is None:
        raise InvalidTokenError("Missing bearer token")
    return decode_access_token(credentials.credentials)


async def get_current_user(
    payload: Annotated[dict, Depends(current_user_payload)],
    session: AsyncSession = Depends(get_db),
) -> User:
    """Resolve the token's user; 401 if deleted or deactivated, 401 on token
    version mismatch (global logout via settings.TOKEN_VERSION bump)."""
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise InvalidTokenError("Malformed token subject") from exc
    if payload.get("ver") != settings.TOKEN_VERSION:
        raise InvalidTokenError("Token version is no longer valid")

    user = await UserRepository(session).get(user_id)
    if user is None or not user.is_active:
        raise InvalidTokenError("User no longer exists or is deactivated")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole):
    """Dependency factory: allow only the given roles (admin always passes)."""

    async def _guard(user: CurrentUser) -> User:
        if user.role != UserRole.ADMIN and user.role not in roles:
            raise PermissionDeniedError("Insufficient role for this operation")
        return user

    return _guard


# Common guards
RequireAdmin = require_roles(UserRole.ADMIN)
RequireEditor = require_roles(UserRole.EDITOR)

DB = Annotated[AsyncSession, Depends(get_db)]
Editor = Annotated[User, Depends(RequireEditor)]

def ok(data):
    return {"success": True, "data": data}
