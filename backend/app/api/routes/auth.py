"""Authentication endpoints: register, login, refresh, logout, me."""
import logging

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import PermissionDeniedError
from app.core.rate_limit import rate_limit_auth
from app.core.security import InvalidTokenError
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
)
from app.schemas.user import UserRead
from app.services.auth import AuthService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_context(request: Request) -> dict:
    """Extract client context for session auditing (best-effort)."""
    ip = request.client.host if request.client else None
    return {"ip_address": ip, "user_agent": request.headers.get("user-agent", "")[:512]}


COOKIE = "pn_session"
COOKIE_PATH = settings.API_V1_PREFIX + "/auth"


def browser(request):
    return request.headers.get("x-studio-session") == "cookie"


def refresh_value(request, payload):
    if browser(request):
        raw = request.cookies.get(COOKIE)
    else:
        raw = payload.refresh_token if payload else None
    if not raw:
        raise InvalidTokenError("Session missing")
    return raw


def _auth_response(user, tokens, request, response) -> dict:
    data = tokens.model_dump()
    if browser(request):
        response.set_cookie(COOKIE, data.pop("refresh_token"),
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            path=COOKIE_PATH, httponly=True, samesite="strict",
            secure=settings.APP_ENV != "development" or request.url.scheme == "https")

    return {
        "success": True,
        "data": {
            "user": UserRead.model_validate(user).model_dump(mode="json"),
            "tokens": data,
        },
    }


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Create an account and receive an initial token pair."""
    if not settings.ALLOW_REGISTRATION:
        raise PermissionDeniedError("Registration is closed. Contact the workspace administrator.")
    service = AuthService(session, **_client_context(request))
    user, tokens = await service.register(**payload.model_dump())
    logger.info("New user registered: id=%s", user.id)
    return _auth_response(user, tokens, request, response)


@router.post("/login", dependencies=[Depends(rate_limit_auth)])
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Exchange credentials for a token pair (rotates refresh session)."""
    service = AuthService(session, **_client_context(request))
    user, tokens = await service.login(**payload.model_dump())
    logger.info("User logged in: id=%s", user.id)
    return _auth_response(user, tokens, request, response)


@router.post("/refresh")
async def refresh_tokens(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Exchange a refresh token for a new pair (old one is revoked)."""
    service = AuthService(session, **_client_context(request))
    user, tokens = await service.refresh(refresh_value(request, payload))
    return _auth_response(user, tokens, request, response)


@router.post("/logout")
async def logout(request: Request, response: Response, payload: LogoutRequest | None = None, session: AsyncSession = Depends(get_db)) -> dict:
    """Revoke the presented refresh token (idempotent)."""
    await AuthService(session).logout(refresh_value(request, payload))
    response.delete_cookie(COOKIE, path=COOKIE_PATH)
    return {"success": True, "data": {"logged_out": True}}


@router.post("/logout-all")
async def logout_all(
    response: Response,
    user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Revoke every refresh session for the authenticated user."""
    count = await AuthService(session).logout_all(user)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)
    return {"success": True, "data": {"sessions_revoked": count}}


@router.get("/me")
async def me(user: CurrentUser) -> dict:
    """Return the authenticated user's profile."""
    return {
        "success": True,
        "data": UserRead.model_validate(user).model_dump(mode="json"),
    }
