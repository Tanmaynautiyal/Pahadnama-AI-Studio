"""Authentication flow tests: register, login, refresh, logout, guards."""
import pytest
from httpx import AsyncClient

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.usefixtures("db_available"),
]

PASSWORD = "supersecret123"


async def _register(client: AsyncClient, api_prefix: str, email: str, **overrides) -> dict:
    payload = {
        "email": email,
        "password": PASSWORD,
        "full_name": "Test User",
        **overrides,
    }
    resp = await client.post(f"{api_prefix}/auth/register", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]


class TestRegistration:
    async def test_register_returns_user_and_tokens(
        self, client: AsyncClient, api_prefix: str
    ) -> None:
        data = await _register(client, api_prefix, "new-user@example.com")
        user, tokens = data["user"], data["tokens"]
        assert user["email"] == "new-user@example.com"
        assert user["role"] == "viewer"
        assert "password" not in user and "password_hash" not in user
        assert tokens["token_type"] == "bearer"
        assert len(tokens["access_token"]) > 20
        assert len(tokens["refresh_token"]) > 20

    async def test_duplicate_email_conflict(
        self, client: AsyncClient, api_prefix: str
    ) -> None:
        await _register(client, api_prefix, "dupe@example.com")
        resp = await client.post(
            f"{api_prefix}/auth/register",
            json={"email": "dupe@example.com", "password": PASSWORD, "full_name": "Dupe"},
        )
        assert resp.status_code == 409
        assert resp.json()["error"]["code"] == "conflict"

    async def test_short_password_rejected(self, client: AsyncClient, api_prefix: str) -> None:
        resp = await client.post(
            f"{api_prefix}/auth/register",
            json={"email": "weak@example.com", "password": "short", "full_name": "W"},
        )
        assert resp.status_code == 422


class TestLogin:
    async def test_login_success_updates_last_login(
        self, client: AsyncClient, api_prefix: str
    ) -> None:
        await _register(client, api_prefix, "login-me@example.com")
        resp = await client.post(
            f"{api_prefix}/auth/login",
            json={"email": "login-me@example.com", "password": PASSWORD},
        )
        assert resp.status_code == 200, resp.text
        user = resp.json()["data"]["user"]
        assert user["last_login_at"] is not None

    async def test_login_wrong_password(self, client: AsyncClient, api_prefix: str) -> None:
        await _register(client, api_prefix, "wrongpw@example.com")
        resp = await client.post(
            f"{api_prefix}/auth/login",
            json={"email": "wrongpw@example.com", "password": "not-the-password"},
        )
        assert resp.status_code == 422
        # Do not leak whether the email exists
        assert resp.json()["error"]["message"] == "Incorrect email or password"

    async def test_login_unknown_email_same_message(
        self, client: AsyncClient, api_prefix: str
    ) -> None:
        resp = await client.post(
            f"{api_prefix}/auth/login",
            json={"email": "ghost@example.com", "password": "whatever123"},
        )
        assert resp.status_code == 422
        assert resp.json()["error"]["message"] == "Incorrect email or password"


class TestMe:
    async def test_me_requires_token(self, client: AsyncClient, api_prefix: str) -> None:
        resp = await client.get(f"{api_prefix}/auth/me")
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "invalid_token"

    async def test_me_returns_current_user(
        self, client: AsyncClient, api_prefix: str
    ) -> None:
        data = await _register(client, api_prefix, "me@example.com")
        headers = {"Authorization": f"Bearer {data['tokens']['access_token']}"}
        resp = await client.get(f"{api_prefix}/auth/me", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["data"]["email"] == "me@example.com"

    async def test_me_rejects_garbage_token(self, client: AsyncClient, api_prefix: str) -> None:
        resp = await client.get(
            f"{api_prefix}/auth/me", headers={"Authorization": "Bearer garbage.token.here"}
        )
        assert resp.status_code == 401


class TestRefresh:
    async def test_refresh_rotates_tokens(self, client: AsyncClient, api_prefix: str) -> None:
        data = await _register(client, api_prefix, "rotator@example.com")
        old_refresh = data["tokens"]["refresh_token"]
        resp = await client.post(
            f"{api_prefix}/auth/refresh", json={"refresh_token": old_refresh}
        )
        assert resp.status_code == 200, resp.text
        new_tokens = resp.json()["data"]["tokens"]
        assert new_tokens["refresh_token"] != old_refresh

        # Old token is now revoked — reuse is detected and punished.
        resp = await client.post(
            f"{api_prefix}/auth/refresh", json={"refresh_token": old_refresh}
        )
        assert resp.status_code == 422

        # Reuse revokes the whole family: the new token no longer works.
        resp = await client.post(
            f"{api_prefix}/auth/refresh", json={"refresh_token": new_tokens["refresh_token"]}
        )
        assert resp.status_code == 422

    async def test_refresh_invalid_token(self, client: AsyncClient, api_prefix: str) -> None:
        resp = await client.post(
            f"{api_prefix}/auth/refresh", json={"refresh_token": "x" * 40}
        )
        assert resp.status_code == 422


class TestLogout:
    async def test_logout_revokes_refresh_token(
        self, client: AsyncClient, api_prefix: str
    ) -> None:
        data = await _register(client, api_prefix, "bye@example.com")
        refresh = data["tokens"]["refresh_token"]
        resp = await client.post(f"{api_prefix}/auth/logout", json={"refresh_token": refresh})
        assert resp.status_code == 200

        resp = await client.post(f"{api_prefix}/auth/refresh", json={"refresh_token": refresh})
        assert resp.status_code == 422

    async def test_logout_all_requires_auth(self, client: AsyncClient, api_prefix: str) -> None:
        resp = await client.post(f"{api_prefix}/auth/logout-all")
        assert resp.status_code == 401


class TestResourceGuards:
    async def test_topics_require_auth(self, client: AsyncClient, api_prefix: str) -> None:
        resp = await client.get(f"{api_prefix}/topics")
        assert resp.status_code == 401

    async def test_authenticated_user_can_read(
        self, client: AsyncClient, api_prefix: str
    ) -> None:
        data = await _register(client, api_prefix, "reader@example.com")
        headers = {"Authorization": f"Bearer {data['tokens']['access_token']}"}
        resp = await client.get(f"{api_prefix}/topics", headers=headers)
        assert resp.status_code == 200

    async def test_viewer_cannot_create_topics(
        self, client: AsyncClient, api_prefix: str
    ) -> None:
        data = await _register(client, api_prefix, "viewer@example.com")
        headers = {"Authorization": f"Bearer {data['tokens']['access_token']}"}
        resp = await client.post(
            f"{api_prefix}/topics",
            json={"title": "Nope"},
            headers=headers,
        )
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "permission_denied"


class TestAdminUsers:
    async def test_users_list_requires_admin(self, client: AsyncClient, api_prefix: str) -> None:
        data = await _register(client, api_prefix, "nonadmin@example.com")
        headers = {"Authorization": f"Bearer {data['tokens']['access_token']}"}
        resp = await client.get(f"{api_prefix}/users", headers=headers)
        assert resp.status_code == 403

    async def test_admin_can_list_users(self, client: AsyncClient, api_prefix: str) -> None:
        # First registered user is promoted to admin directly in the DB.
        data = await _register(client, api_prefix, "boss@example.com")
        from sqlalchemy import select

        from app.core.database import AsyncSessionLocal
        from app.models.enums import UserRole
        from app.models.user import User

        async with AsyncSessionLocal() as session:
            user = (
                await session.execute(select(User).where(User.email == "boss@example.com"))
            ).scalar_one()
            user.role = UserRole.ADMIN
            await session.commit()

        headers = {"Authorization": f"Bearer {data['tokens']['access_token']}"}
        resp = await client.get(f"{api_prefix}/users", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["success"] is True

    async def test_admin_create_user_hashes_password(
        self, client: AsyncClient, api_prefix: str
    ) -> None:
        data = await _register(client, api_prefix, "boss2@example.com")
        from sqlalchemy import select

        from app.core.database import AsyncSessionLocal
        from app.models.enums import UserRole
        from app.models.user import User

        async with AsyncSessionLocal() as session:
            user = (
                await session.execute(select(User).where(User.email == "boss2@example.com"))
            ).scalar_one()
            user.role = UserRole.ADMIN
            await session.commit()

        headers = {"Authorization": f"Bearer {data['tokens']['access_token']}"}
        resp = await client.post(
            f"{api_prefix}/users",
            json={
                "email": "created-by-admin@example.com",
                "password": "anothersecret1",
                "full_name": "Admin Made",
                "role": "editor",
            },
            headers=headers,
        )
        assert resp.status_code == 201, resp.text
        created = resp.json()["data"]
        assert created["role"] == "editor"
        assert "password" not in created and "password_hash" not in created
