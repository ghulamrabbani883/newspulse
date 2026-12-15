import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update

from app.core.database import AsyncSessionLocal
from app.main import app
from app.models.refresh_session import RefreshSession
from app.models.user import User, UserRole


@pytest.fixture
def transport():
    return ASGITransport(app=app)


async def create_account(
    client: AsyncClient,
    role: UserRole = UserRole.MEMBER,
) -> tuple[uuid.UUID, str]:
    email = f"admin-test-{uuid.uuid4().hex}@example.com"
    password = "SecureNewsPulsePassword123!"

    registration = await client.post(
        "/auth/register",
        json={
            "email": email,
            "password": password,
            "display_name": "Admin Test",
        },
    )
    assert registration.status_code == 201

    user_id = uuid.UUID(registration.json()["id"])

    if role != UserRole.MEMBER:
        async with AsyncSessionLocal() as session:
            await session.execute(
                update(User).where(User.id == user_id).values(role=role.value)
            )
            await session.commit()

    login = await client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200

    return user_id, login.json()["access_token"]


@pytest.mark.asyncio
async def test_admin_can_list_users(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        _, token = await create_account(client, UserRole.ADMIN)

        response = await client.get(
            "/admin/users",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 200

    data = response.json()
    assert "items" in data
    assert "total" in data
    assert data["limit"] == 50
    assert data["offset"] == 0


@pytest.mark.asyncio
async def test_non_admin_cannot_list_users(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        _, token = await create_account(client)

        response = await client.get(
            "/admin/users",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_can_change_user_role(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        _, admin_token = await create_account(client, UserRole.ADMIN)
        target_id, _ = await create_account(client)

        response = await client.patch(
            f"/admin/users/{target_id}/role",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"role": "editor"},
        )

    assert response.status_code == 200
    assert response.json()["role"] == "editor"

    async with AsyncSessionLocal() as session:
        user = await session.get(User, target_id)
        assert user is not None
        assert user.role == UserRole.EDITOR.value


@pytest.mark.asyncio
async def test_admin_cannot_demote_themselves(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        admin_id, token = await create_account(
            client,
            UserRole.ADMIN,
        )

        response = await client.patch(
            f"/admin/users/{admin_id}/role",
            headers={"Authorization": f"Bearer {token}"},
            json={"role": "member"},
        )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_admin_cannot_deactivate_themselves(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        admin_id, token = await create_account(
            client,
            UserRole.ADMIN,
        )

        response = await client.patch(
            f"/admin/users/{admin_id}/status",
            headers={"Authorization": f"Bearer {token}"},
            json={"is_active": False},
        )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_deactivating_user_revokes_sessions(transport):
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        admin_id, admin_token = await create_account(
            client,
            UserRole.ADMIN,
        )
        target_id, target_token = await create_account(client)

        response = await client.patch(
            f"/admin/users/{target_id}/status",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"is_active": False},
        )

        assert response.status_code == 200
        assert response.json()["is_active"] is False

        me_response = await client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {target_token}"},
        )
        assert me_response.status_code == 401

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(RefreshSession).where(RefreshSession.user_id == target_id)
            )
            sessions = result.scalars().all()

            assert sessions
            assert all(item.revoked_at is not None for item in sessions)

            admin = await session.get(User, admin_id)
            assert admin is not None
            assert admin.is_active
