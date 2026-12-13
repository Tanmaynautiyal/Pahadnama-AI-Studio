import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings


def test_secrets_are_required_and_redacted():
    for value in (settings.SECRET_KEY,settings.DATABASE_URL,settings.AI_ENCRYPTION_KEY):
        assert value not in repr(settings)
    with pytest.raises(ValidationError) as err:
        Settings(SECRET_KEY="too-short")
    assert "too-short" not in str(err.value)
    with pytest.raises(ValidationError):
        Settings(ALLOWED_ORIGINS="*")


@pytest.mark.asyncio
@pytest.mark.usefixtures("db_available")
async def test_cookie_session(client,api_prefix,monkeypatch):
    auth=api_prefix+"/auth/"
    headers={"X-Studio-Session":"cookie","Origin":"http://127.0.0.1:5173"}
    data={"email":"cookie@example.org","password":"example-passphrase","full_name":"Session Test"}
    monkeypatch.setattr(settings,"ALLOW_REGISTRATION",False)
    r=await client.post(auth+"register",json=data,headers=headers)
    assert r.status_code==403
    monkeypatch.setattr(settings,"ALLOW_REGISTRATION",True)
    r=await client.post(auth+"register",json=data,headers=headers)
    assert r.status_code==201
    assert "refresh_token" not in r.json()["data"]["tokens"]
    assert r.headers["cache-control"]=="no-store"
    assert "httponly" in r.headers["set-cookie"].lower()
    assert "samesite=strict" in r.headers["set-cookie"].lower()
    old=client.cookies["pn_session"]
    blocked=await client.post(auth+"refresh",headers={**headers,"Origin":"https://untrusted.invalid"})
    assert blocked.status_code==403
    r=await client.post(auth+"refresh",headers=headers)
    assert r.status_code==200
    assert old!=client.cookies["pn_session"]
    assert "refresh_token" not in r.json()["data"]["tokens"]
    r=await client.post(auth+"logout",headers=headers)
    assert r.status_code==200 and "pn_session" not in client.cookies
    assert (await client.post(auth+"refresh",headers=headers)).status_code==401

