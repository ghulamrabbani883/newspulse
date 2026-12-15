import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.main import app
from app.models.refresh_session import RefreshSession
from app.models.user import User

PASSWORD = "SecureNewsPulsePassword123!"
NEW_PASSWORD = "AnotherSecurePassword456!"


@pytest.fixture
def transport():
    return ASGITransport(app=app)


async def register_and_login(
    client: AsyncClient,
    email: str | None = None,
) -> tuple[str, str]:
    email = email or f"account-{uuid.uuid4().hex}@example.com"

    registration = await client.post(
        "/auth/register",
        json={"email": email, "password": PASSWORD},
    )
    assert registration.status_code == 201

    login = await client.post(
        "/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert login.status_code == 200

    return email, login.json()["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def csrf_headers(client: AsyncClient) -> dict[str, str]:
    token = client.cookies.get("newspulse_csrf")
    assert token
    return {"X-CSRF-Token": token}


@pytest.mark.asyncio
async def test_user_can_list_active_sessions(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        _, token = await register_and_login(client)

        response = await client.get(
            "/account/sessions",
            headers=auth_headers(token),
        )

    assert response.status_code == 200

    sessions = response.json()

    assert len(sessions) == 1
    assert sessions[0]["is_current"] is True
    assert sessions[0]["id"]
    assert sessions[0]["created_at"]
    assert sessions[0]["expires_at"]


@pytest.mark.asyncio
async def test_user_can_revoke_current_session(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        _, token = await register_and_login(client)

        sessions_response = await client.get(
            "/account/sessions",
            headers=auth_headers(token),
        )
        session_id = sessions_response.json()[0]["id"]

        response = await client.delete(
            f"/account/sessions/{session_id}",
            headers={
                **auth_headers(token),
                **csrf_headers(client),
            },
        )

    assert response.status_code == 204
    assert "newspulse_refresh" not in client.cookies
    assert "newspulse_csrf" not in client.cookies


@pytest.mark.asyncio
async def test_user_can_revoke_all_sessions(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        _, token = await register_and_login(client)

        response = await client.delete(
            "/account/sessions",
            headers={
                **auth_headers(token),
                **csrf_headers(client),
            },
        )

        assert response.status_code == 204

        async with AsyncSessionLocal() as session:
            user_result = await session.execute(
                select(User)
                .where(User.email.like("account-%@example.com"))
                .order_by(User.created_at.desc())
            )
            user = user_result.scalars().first()

            assert user is not None

            result = await session.execute(
                select(RefreshSession).where(RefreshSession.user_id == user.id)
            )
            sessions = result.scalars().all()

            assert sessions
            assert all(item.revoked_at is not None for item in sessions)


@pytest.mark.asyncio
async def test_password_change_revokes_refresh_sessions(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        email, token = await register_and_login(client)

        old_refresh_token = client.cookies.get("newspulse_refresh")
        assert old_refresh_token

        response = await client.post(
            "/account/password",
            headers={
                **auth_headers(token),
                **csrf_headers(client),
            },
            json={
                "current_password": PASSWORD,
                "new_password": NEW_PASSWORD,
            },
        )

        assert response.status_code == 204
        assert "newspulse_refresh" not in client.cookies

        async with AsyncSessionLocal() as session:
            user_result = await session.execute(select(User).where(User.email == email))
            user = user_result.scalar_one()

            result = await session.execute(
                select(RefreshSession).where(RefreshSession.user_id == user.id)
            )
            sessions = result.scalars().all()

            assert sessions
            assert all(item.revoked_at is not None for item in sessions)

        old_login = await client.post(
            "/auth/login",
            json={
                "email": email,
                "password": PASSWORD,
            },
        )
        assert old_login.status_code == 401

        new_login = await client.post(
            "/auth/login",
            json={
                "email": email,
                "password": NEW_PASSWORD,
            },
        )
        assert new_login.status_code == 200


@pytest.mark.asyncio
async def test_password_change_rejects_wrong_current_password(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        _, token = await register_and_login(client)

        response = await client.post(
            "/account/password",
            headers={
                **auth_headers(token),
                **csrf_headers(client),
            },
            json={
                "current_password": "WrongCurrentPassword123!",
                "new_password": NEW_PASSWORD,
            },
        )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_password_change_accepts_eight_characters_and_rejects_seven(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        email, token = await register_and_login(client)
        headers = {
            **auth_headers(token),
            **csrf_headers(client),
        }

        too_short = await client.post(
            "/account/password",
            headers=headers,
            json={
                "current_password": PASSWORD,
                "new_password": "1234567",
            },
        )
        assert too_short.status_code == 422

        accepted = await client.post(
            "/account/password",
            headers=headers,
            json={
                "current_password": PASSWORD,
                "new_password": "12345678",
            },
        )
        assert accepted.status_code == 204

        login = await client.post(
            "/auth/login",
            json={"email": email, "password": "12345678"},
        )

    assert login.status_code == 200


@pytest.mark.asyncio
async def test_revoke_all_sessions_invalidates_access_tokens(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        _, token = await register_and_login(client)

        before = await client.get(
            "/auth/me",
            headers=auth_headers(token),
        )
        assert before.status_code == 200

        response = await client.delete(
            "/account/sessions",
            headers={
                **auth_headers(token),
                **csrf_headers(client),
            },
        )
        assert response.status_code == 204

        after = await client.get(
            "/auth/me",
            headers=auth_headers(token),
        )

    assert after.status_code == 401


@pytest.mark.asyncio
async def test_password_change_invalidates_access_tokens(transport):
    password = "SecureNewsPulsePassword123!"
    new_password = "AnotherSecurePassword456!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        email, token = await register_and_login(client)

        response = await client.post(
            "/account/password",
            headers={
                **auth_headers(token),
                **csrf_headers(client),
            },
            json={
                "current_password": password,
                "new_password": new_password,
            },
        )

        assert response.status_code == 204

        old_token_response = await client.get(
            "/auth/me",
            headers=auth_headers(token),
        )

        new_login = await client.post(
            "/auth/login",
            json={
                "email": email,
                "password": new_password,
            },
        )

    assert old_token_response.status_code == 401
    assert new_login.status_code == 200
