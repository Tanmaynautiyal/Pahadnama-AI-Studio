"""Unit tests: pagination math, response envelopes, app import."""
import math

import pytest

from app.main import app
from app.utils.pagination import Pagination, pagination_meta


class TestPagination:
    def test_offset(self) -> None:
        assert Pagination(page=1, page_size=20).offset == 0
        assert Pagination(page=3, page_size=10).offset == 20

    def test_meta_exact_pages(self) -> None:
        meta = pagination_meta(Pagination(page=1, page_size=10), 40)
        assert meta["total_pages"] == 4

    def test_meta_partial_page(self) -> None:
        meta = pagination_meta(Pagination(page=1, page_size=10), 41)
        assert meta["total_pages"] == math.ceil(41 / 10) == 5


class TestApp:
    def test_app_imports(self) -> None:
        """Importing the app exercises every router, schema and model."""
        assert app.title == "Pahadnama AI Studio"

    def test_all_routes_registered(self) -> None:
        paths = {r.path for r in app.routes}
        for expected in (
            "/api/v1/health",
            "/api/v1/health/ready",
            "/api/v1/auth/register",
            "/api/v1/auth/login",
            "/api/v1/auth/refresh",
            "/api/v1/auth/logout",
            "/api/v1/auth/logout-all",
            "/api/v1/auth/me",
            "/api/v1/users",
            "/api/v1/topics",
            "/api/v1/research-sources",
            "/api/v1/scripts",
            "/api/v1/media-assets",
            "/api/v1/videos",
            "/api/v1/scheduled-posts",
            "/api/v1/social-accounts",
            "/api/v1/generation-jobs",
        ):
            assert expected in paths, f"missing route: {expected}"


@pytest.mark.parametrize(
    ("total", "page_size", "expected_pages"),
    [(0, 20, 0), (1, 20, 1), (20, 20, 1), (21, 20, 2), (100, 100, 1)],
)
def test_total_pages_matrix(total: int, page_size: int, expected_pages: int) -> None:
    assert pagination_meta(Pagination(page=1, page_size=page_size), total)["total_pages"] == expected_pages


class TestPasswordHashing:
    def test_hash_and_verify(self) -> None:
        from app.core.security import hash_password, needs_rehash, verify_password

        hashed = hash_password("s3cret-password")
        assert hashed != "s3cret-password"
        assert hashed.startswith("$argon2")
        assert verify_password("s3cret-password", hashed) is True
        assert verify_password("wrong", hashed) is False
        assert needs_rehash(hashed) is False

    def test_verify_malformed_hash_is_false(self) -> None:
        from app.core.security import verify_password

        assert verify_password("x", "not-a-hash") is False

    def test_unique_salts(self) -> None:
        from app.core.security import hash_password

        assert hash_password("same") != hash_password("same")


class TestJwtTokens:
    def test_create_and_decode(self) -> None:
        from app.core.security import create_access_token, decode_access_token

        token, expires_at = create_access_token(user_id=42, role="editor")
        payload = decode_access_token(token)
        assert payload["sub"] == "42"
        assert payload["role"] == "editor"
        assert payload["exp"] == int(expires_at.timestamp())
        assert payload["jti"]

    def test_expired_token_rejected(self) -> None:
        import jwt as pyjwt

        from app.core.config import settings
        from app.core.security import InvalidTokenError, decode_access_token

        token = pyjwt.encode(
            {"sub": "1", "exp": 1}, settings.SECRET_KEY, algorithm="HS256"
        )
        with pytest.raises(InvalidTokenError):
            decode_access_token(token)

    def test_wrong_signature_rejected(self) -> None:
        import jwt as pyjwt

        from app.core.security import InvalidTokenError, decode_access_token

        token = pyjwt.encode({"sub": "1"}, "other-secret", algorithm="HS256")
        with pytest.raises(InvalidTokenError):
            decode_access_token(token)


class TestRateLimiter:
    def test_allows_under_limit_blocks_over(self) -> None:
        from app.core.exceptions import RateLimitError
        from app.core.rate_limit import SlidingWindowLimiter

        limiter = SlidingWindowLimiter(max_attempts=3, window_seconds=60)
        for _ in range(3):
            limiter.check("client-a")
        with pytest.raises(RateLimitError):
            limiter.check("client-a")
        limiter.check("client-b")  # independent keys

    def test_window_slides(self) -> None:
        from app.core.rate_limit import SlidingWindowLimiter

        limiter = SlidingWindowLimiter(max_attempts=1, window_seconds=0.05)
        limiter.check("sliding")
        with pytest.raises(Exception):  # noqa: B017 - RateLimitError
            limiter.check("sliding")
        import time

        time.sleep(0.1)
        limiter.check("sliding")  # window passed — allowed again
