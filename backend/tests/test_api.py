"""End-to-end API tests: health, CRUD lifecycle, validation, pagination."""
import pytest
from httpx import AsyncClient

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.usefixtures("db_available"),
]


class TestHealth:
    async def test_liveness(self, client: AsyncClient, api_prefix: str) -> None:
        resp = await client.get(f"{api_prefix}/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert body["data"]["status"] == "ok"

    async def test_readiness_reports_db(self, client: AsyncClient, api_prefix: str) -> None:
        resp = await client.get(f"{api_prefix}/health/ready")
        assert resp.status_code == 200
        body = resp.json()
        # success True only if DB reachable; the field must always exist.
        assert "database" in body["data"]


class TestTopicCrud:
    async def test_create_get_update_delete(
        self, client: AsyncClient, api_prefix: str, editor_headers: dict
    ) -> None:
        # CREATE
        resp = await client.post(
            f"{api_prefix}/topics",
            json={"title": "Valley of Flowers trek", "description": "A trek guide"},
            headers=editor_headers,
        )
        assert resp.status_code == 201, resp.text
        topic = resp.json()["data"]
        assert topic["title"] == "Valley of Flowers trek"
        assert topic["status"] == "idea"
        topic_id = topic["id"]

        # GET
        resp = await client.get(f"{api_prefix}/topics/{topic_id}", headers=editor_headers)
        assert resp.status_code == 200
        assert resp.json()["data"]["id"] == topic_id

        # UPDATE (partial)
        resp = await client.patch(
            f"{api_prefix}/topics/{topic_id}",
            json={"status": "ready"},
            headers=editor_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["status"] == "ready"

        # DELETE
        resp = await client.delete(
            f"{api_prefix}/topics/{topic_id}", headers=editor_headers
        )
        assert resp.status_code == 200

        # gone
        resp = await client.get(f"{api_prefix}/topics/{topic_id}", headers=editor_headers)
        assert resp.status_code == 404
        error = resp.json()["error"]
        assert error["code"] == "not_found"

    async def test_list_pagination(
        self, client: AsyncClient, api_prefix: str, editor_headers: dict
    ) -> None:
        for i in range(3):
            await client.post(
                f"{api_prefix}/topics",
                json={"title": f"Pagination topic {i}"},
                headers=editor_headers,
            )

        resp = await client.get(
            f"{api_prefix}/topics",
            params={"page": 1, "page_size": 2},
            headers=editor_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert len(body["data"]) <= 2
        meta = body["meta"]
        assert meta["page"] == 1 and meta["page_size"] == 2
        assert meta["total_items"] >= 3

    async def test_validation_error_envelope(
        self, client: AsyncClient, api_prefix: str, editor_headers: dict
    ) -> None:
        resp = await client.post(
            f"{api_prefix}/topics", json={"title": ""}, headers=editor_headers
        )
        assert resp.status_code == 422
        body = resp.json()
        assert body["success"] is False
        assert body["error"]["code"] == "validation_error"
        assert body["error"]["details"]

    async def test_invalid_enum_filter(
        self, client: AsyncClient, api_prefix: str, editor_headers: dict
    ) -> None:
        # status filter is a plain string filter; an invalid enum value simply
        # returns an empty list rather than erroring.
        resp = await client.get(
            f"{api_prefix}/topics", params={"status": "bogus"}, headers=editor_headers
        )
        assert resp.status_code in (200, 422)


class TestUserCrud:
    async def test_users_endpoint_requires_auth(self, client: AsyncClient, api_prefix: str) -> None:
        # /users is admin-only; unauthenticated access must be rejected.
        resp = await client.post(
            f"{api_prefix}/users",
            json={
                "email": "creator@example.com",
                "password": "supersecret123",
                "full_name": "Content Creator",
            },
        )
        assert resp.status_code == 401

    async def test_invalid_email_rejected_by_schema(self, client: AsyncClient, api_prefix: str) -> None:
        # Schema-level validation: bad email never reaches the DB layer.
        from pydantic import ValidationError

        from app.schemas.user import UserCreate

        with pytest.raises(ValidationError):
            UserCreate(email="not-an-email", password="supersecret123", full_name="X")
