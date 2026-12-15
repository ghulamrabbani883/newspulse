import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update

from app.core.database import AsyncSessionLocal
from app.core.security import (
    create_access_token,
    create_csrf_token,
    verify_password,
)
from app.main import app
from app.models.refresh_session import RefreshSession
from app.models.user import User
from app.services.sessions import hash_refresh_token

REFRESH_COOKIE_NAME = "newspulse_refresh"
CSRF_COOKIE_NAME = "newspulse_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"


@pytest.fixture
def transport():
    return ASGITransport(app=app)


def csrf_headers(client: AsyncClient) -> dict[str, str]:
    """Return the CSRF header matching the client's current CSRF cookie."""
    token = client.cookies.get(CSRF_COOKIE_NAME)
    assert token is not None
    return {CSRF_HEADER_NAME: token}


def set_test_csrf_cookie(client: AsyncClient) -> str:
    """Set a valid CSRF cookie for tests that don't perform login."""
    token = create_csrf_token()
    client.cookies.set(CSRF_COOKIE_NAME, token)
    return token


@pytest.mark.asyncio
async def test_register_user(transport):
    email = f"test-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/auth/register",
            json={
                "email": email,
                "password": password,
                "display_name": "Test User",
            },
        )

        assert response.status_code == 201

        data = response.json()
        assert data["email"] == email
        assert data["display_name"] == "Test User"
        assert data["is_active"] is True
        assert data["is_verified"] is False
        assert "password" not in data
        assert "password_hash" not in data

        duplicate_response = await client.post(
            "/auth/register",
            json={
                "email": email,
                "password": password,
            },
        )

        assert duplicate_response.status_code == 409

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.email == email))
        user = result.scalar_one()

        assert user.password_hash != password
        assert verify_password(password, user.password_hash)


@pytest.mark.asyncio
async def test_registration_rejects_short_password(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/auth/register",
            json={
                "email": f"short-{uuid.uuid4().hex}@example.com",
                "password": "1234567",
            },
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_registration_accepts_eight_character_password(transport):
    email = f"eight-char-{uuid.uuid4().hex}@example.com"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/auth/register",
            json={"email": email, "password": "12345678"},
        )
        assert response.status_code == 201

        login = await client.post(
            "/auth/login",
            json={"email": email, "password": "12345678"},
        )

    assert login.status_code == 200


@pytest.mark.asyncio
async def test_login_and_get_current_user(transport):
    email = f"login-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        registration = await client.post(
            "/auth/register",
            json={
                "email": email,
                "password": password,
                "display_name": "Login Test",
            },
        )
        assert registration.status_code == 201

        login_response = await client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )

        assert login_response.status_code == 200

        token_data = login_response.json()
        assert token_data["token_type"] == "bearer"
        assert token_data["expires_in"] == 900
        assert token_data["access_token"]

        assert REFRESH_COOKIE_NAME in client.cookies
        assert CSRF_COOKIE_NAME in client.cookies

        assert "httponly" in login_response.headers["set-cookie"].lower()
        assert "access_token" not in login_response.cookies
        assert "refresh_token" not in token_data

        csrf_token = client.cookies.get(CSRF_COOKIE_NAME)
        assert csrf_token
        set_cookie_headers = login_response.headers.get_list("set-cookie")

        refresh_cookie_header = next(
            header
            for header in set_cookie_headers
            if header.startswith(f"{REFRESH_COOKIE_NAME}=")
        )

        csrf_cookie_header = next(
            header
            for header in set_cookie_headers
            if header.startswith(f"{CSRF_COOKIE_NAME}=")
        )

        assert "httponly" in refresh_cookie_header.lower()
        assert "httponly" not in csrf_cookie_header.lower()

        assert REFRESH_COOKIE_NAME in client.cookies
        assert CSRF_COOKIE_NAME in client.cookies

        assert "access_token" not in login_response.cookies
        assert "refresh_token" not in token_data

        me_response = await client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token_data['access_token']}"},
        )

        assert me_response.status_code == 200
        assert me_response.json()["email"] == email
        assert me_response.json()["display_name"] == "Login Test"


@pytest.mark.asyncio
async def test_login_rejects_invalid_credentials(transport):
    email = f"invalid-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        registration = await client.post(
            "/auth/register",
            json={"email": email, "password": password},
        )
        assert registration.status_code == 201

        wrong_password = await client.post(
            "/auth/login",
            json={"email": email, "password": "WrongPassword123!"},
        )

        unknown_email = await client.post(
            "/auth/login",
            json={
                "email": f"unknown-{uuid.uuid4().hex}@example.com",
                "password": password,
            },
        )

        assert wrong_password.status_code == 401
        assert unknown_email.status_code == 401
        assert wrong_password.json()["detail"] == unknown_email.json()["detail"]


@pytest.mark.asyncio
async def test_login_rejects_inactive_user(transport):
    email = f"inactive-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        registration = await client.post(
            "/auth/register",
            json={"email": email, "password": password},
        )
        assert registration.status_code == 201

        async with AsyncSessionLocal() as session:
            await session.execute(
                update(User).where(User.email == email).values(is_active=False)
            )
            await session.commit()

        response = await client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )

        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid email or password."


@pytest.mark.asyncio
async def test_current_user_rejects_malformed_token(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/auth/me",
            headers={"Authorization": "Bearer invalid.token.value"},
        )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_current_user_rejects_expired_token(transport):
    email = f"expired-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        registration = await client.post(
            "/auth/register",
            json={"email": email, "password": password},
        )
        assert registration.status_code == 201

        user_id = uuid.UUID(registration.json()["id"])

        expired_token = create_access_token(
            user_id,
            token_version=0,
            expires_delta=timedelta(seconds=-1),
        )

        response = await client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_rotation_and_token_reuse_revokes_family(transport):
    email = f"rotation-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        registration = await client.post(
            "/auth/register",
            json={"email": email, "password": password},
        )
        assert registration.status_code == 201

        login = await client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200

        old_token = client.cookies.get(REFRESH_COOKIE_NAME)
        assert old_token

        first_refresh = await client.post(
            "/auth/refresh",
            headers=csrf_headers(client),
        )

        assert first_refresh.status_code == 200
        assert first_refresh.json()["access_token"]
        assert first_refresh.json()["token_type"] == "bearer"

        new_token = client.cookies.get(REFRESH_COOKIE_NAME)
        assert new_token
        assert new_token != old_token

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(RefreshSession).where(
                    RefreshSession.user_id == uuid.UUID(registration.json()["id"])
                )
            )
            sessions = result.scalars().all()

            assert len(sessions) == 2
            assert hash_refresh_token(old_token) in {
                item.token_hash for item in sessions
            }
            assert all(
                item.token_hash not in {old_token, new_token} for item in sessions
            )

            old_session = next(
                item
                for item in sessions
                if item.token_hash == hash_refresh_token(old_token)
            )
            new_session = next(
                item
                for item in sessions
                if item.token_hash == hash_refresh_token(new_token)
            )

            assert old_session.revoked_at is not None
            assert old_session.replaced_by_id == new_session.id
            assert new_session.revoked_at is None
            family_id = old_session.family_id

        # Simulate reuse of the already-rotated token.
        client.cookies.set(REFRESH_COOKIE_NAME, old_token)

        reuse_response = await client.post(
            "/auth/refresh",
            headers=csrf_headers(client),
        )

        assert reuse_response.status_code == 401

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(RefreshSession).where(RefreshSession.family_id == family_id)
            )
            family_sessions = result.scalars().all()

            assert len(family_sessions) == 2
            assert all(item.revoked_at is not None for item in family_sessions)


@pytest.mark.asyncio
async def test_refresh_rejects_unknown_token(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        client.cookies.set(
            REFRESH_COOKIE_NAME,
            "unknown-refresh-token",
        )
        token = set_test_csrf_cookie(client)

        response = await client.post(
            "/auth/refresh",
            headers={CSRF_HEADER_NAME: token},
        )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_rejects_expired_token(transport):
    email = f"refresh-expired-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        registration = await client.post(
            "/auth/register",
            json={"email": email, "password": password},
        )
        assert registration.status_code == 201

        login = await client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200

        raw_token = client.cookies.get(REFRESH_COOKIE_NAME)
        assert raw_token

        async with AsyncSessionLocal() as session:
            await session.execute(
                update(RefreshSession)
                .where(RefreshSession.token_hash == hash_refresh_token(raw_token))
                .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
            )
            await session.commit()

        response = await client.post(
            "/auth/refresh",
            headers=csrf_headers(client),
        )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_inactive_user_cannot_refresh(transport):
    email = f"refresh-inactive-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        registration = await client.post(
            "/auth/register",
            json={"email": email, "password": password},
        )
        assert registration.status_code == 201

        login = await client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200

        user_id = uuid.UUID(registration.json()["id"])

        async with AsyncSessionLocal() as session:
            await session.execute(
                update(User).where(User.id == user_id).values(is_active=False)
            )
            await session.commit()

        response = await client.post(
            "/auth/refresh",
            headers=csrf_headers(client),
        )

        assert response.status_code == 401

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(RefreshSession).where(RefreshSession.user_id == user_id)
            )
            sessions = result.scalars().all()

            assert sessions
            assert all(item.revoked_at is not None for item in sessions)


@pytest.mark.asyncio
async def test_concurrent_refresh_requests_are_serialized(transport):
    email = f"concurrent-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with (
        AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client_a,
        AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client_b,
    ):
        registration = await client_a.post(
            "/auth/register",
            json={"email": email, "password": password},
        )
        assert registration.status_code == 201

        login = await client_a.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200

        original_token = client_a.cookies.get(REFRESH_COOKIE_NAME)
        csrf_token = client_a.cookies.get(CSRF_COOKIE_NAME)

        assert original_token
        assert csrf_token

        client_a.cookies.set(REFRESH_COOKIE_NAME, original_token)
        client_b.cookies.set(REFRESH_COOKIE_NAME, original_token)

        client_a.cookies.set(CSRF_COOKIE_NAME, csrf_token)
        client_b.cookies.set(CSRF_COOKIE_NAME, csrf_token)

        response_a, response_b = await asyncio.gather(
            client_a.post(
                "/auth/refresh",
                headers={CSRF_HEADER_NAME: csrf_token},
            ),
            client_b.post(
                "/auth/refresh",
                headers={CSRF_HEADER_NAME: csrf_token},
            ),
        )

        statuses = sorted([response_a.status_code, response_b.status_code])

        assert statuses == [200, 401]

        user_id = uuid.UUID(registration.json()["id"])

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(RefreshSession).where(RefreshSession.user_id == user_id)
            )
            sessions = result.scalars().all()

            assert len(sessions) == 2
            assert all(item.revoked_at is not None for item in sessions)


@pytest.mark.asyncio
async def test_refresh_rejects_missing_csrf_header(transport):
    email = f"csrf-missing-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        await client.post(
            "/auth/register",
            json={"email": email, "password": password},
        )

        login = await client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200

        response = await client.post("/auth/refresh")

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_refresh_rejects_mismatched_csrf_token(transport):
    email = f"csrf-mismatch-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        await client.post(
            "/auth/register",
            json={"email": email, "password": password},
        )

        login = await client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200

        response = await client.post(
            "/auth/refresh",
            headers={CSRF_HEADER_NAME: "forged-token"},
        )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_logout_revokes_refresh_session(transport):
    email = f"logout-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        await client.post(
            "/auth/register",
            json={"email": email, "password": password},
        )

        login = await client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200

        raw_token = client.cookies.get(REFRESH_COOKIE_NAME)
        csrf_token = client.cookies.get(CSRF_COOKIE_NAME)

        assert raw_token
        assert csrf_token

        logout_response = await client.post(
            "/auth/logout",
            headers={CSRF_HEADER_NAME: csrf_token},
        )

        assert logout_response.status_code == 204

        assert REFRESH_COOKIE_NAME not in client.cookies
        assert CSRF_COOKIE_NAME not in client.cookies

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(RefreshSession).where(
                    RefreshSession.token_hash == hash_refresh_token(raw_token)
                )
            )
            refresh_session = result.scalar_one()

            assert refresh_session.revoked_at is not None

        # Restore the old cookies to simulate a stolen/replayed session.
        client.cookies.set(REFRESH_COOKIE_NAME, raw_token)
        client.cookies.set(CSRF_COOKIE_NAME, csrf_token)

        refresh_response = await client.post(
            "/auth/refresh",
            headers={CSRF_HEADER_NAME: csrf_token},
        )

        assert refresh_response.status_code == 401


@pytest.mark.asyncio
async def test_logout_rejects_missing_csrf_header(transport):
    email = f"logout-csrf-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        await client.post(
            "/auth/register",
            json={"email": email, "password": password},
        )

        login = await client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200

        response = await client.post("/auth/logout")

        assert response.status_code == 403

        # The refresh session must remain active after rejected logout.
        raw_token = client.cookies.get(REFRESH_COOKIE_NAME)
        assert raw_token

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(RefreshSession).where(
                    RefreshSession.token_hash == hash_refresh_token(raw_token)
                )
            )
            refresh_session = result.scalar_one()

            assert refresh_session.revoked_at is None


@pytest.mark.asyncio
async def test_logout_rejects_mismatched_csrf_token(transport):
    email = f"logout-mismatch-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        await client.post(
            "/auth/register",
            json={"email": email, "password": password},
        )

        login = await client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200

        response = await client.post(
            "/auth/logout",
            headers={CSRF_HEADER_NAME: "forged-token"},
        )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_logout_without_refresh_cookie_succeeds(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        response = await client.post("/auth/logout")

    assert response.status_code == 204
    assert REFRESH_COOKIE_NAME in response.headers["set-cookie"]
    assert CSRF_COOKIE_NAME in response.headers["set-cookie"]


@pytest.mark.asyncio
async def test_registration_always_assigns_member_role(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/auth/register",
            json={
                "email": f"rbac-{uuid.uuid4().hex}@example.com",
                "password": "SecureNewsPulsePassword123!",
                "display_name": "RBAC Test",
                "role": "admin",
            },
        )

    assert response.status_code == 201
    assert response.json()["role"] == "member"
