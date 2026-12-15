import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.database import AsyncSessionLocal
from app.main import app
from app.models.article import Article
from app.models.notification import Notification
from app.models.publisher import Publisher

PASSWORD = "SecureNewsPulsePassword123!"
BASE_URL = "http://test"


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url=BASE_URL,
    ) as test_client:
        yield test_client


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def register_and_login(client: AsyncClient) -> tuple[str, str]:
    email = f"notification-{uuid.uuid4().hex}@example.com"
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
    return login.json()["access_token"], email


async def create_notification(
    user_id: uuid.UUID,
    *,
    suffix: str,
) -> uuid.UUID:
    async with AsyncSessionLocal() as session:
        publisher = Publisher(
            name=f"Notification Publisher {suffix}",
            slug=f"notification-publisher-{suffix}",
        )
        session.add(publisher)
        await session.flush()

        article = Article(
            publisher_id=publisher.id,
            title=f"Notification Article {suffix}",
            slug=f"notification-article-{suffix}",
            content="Notification test content.",
            status="published",
        )
        session.add(article)
        await session.flush()

        notification = Notification(
            user_id=user_id,
            article_id=article.id,
            title=article.title,
            message="A test notification.",
        )
        session.add(notification)
        await session.commit()
        return notification.id


@pytest.mark.asyncio
async def test_notifications_are_paginated_and_read_actions_are_user_scoped():
    async with (
        AsyncClient(
            transport=ASGITransport(app=app),
            base_url=BASE_URL,
        ) as owner_client,
        AsyncClient(
            transport=ASGITransport(app=app),
            base_url=BASE_URL,
        ) as other_client,
    ):
        owner_token, _ = await register_and_login(owner_client)
        other_token, _ = await register_and_login(other_client)
        owner_id = uuid.UUID(
            (await owner_client.get(
                "/auth/me",
                headers=auth_headers(owner_token),
            )).json()["id"]
        )
        other_id = uuid.UUID(
            (await other_client.get(
                "/auth/me",
                headers=auth_headers(other_token),
            )).json()["id"]
        )

        await create_notification(owner_id, suffix=uuid.uuid4().hex)
        await create_notification(owner_id, suffix=uuid.uuid4().hex)
        other_notification_id = await create_notification(
            other_id,
            suffix=uuid.uuid4().hex,
        )

        first_page = await owner_client.get(
            "/account/notifications",
            params={"limit": 1, "offset": 0},
            headers=auth_headers(owner_token),
        )
        unread_count = await owner_client.get(
            "/account/notifications/unread-count",
            headers=auth_headers(owner_token),
        )
        assert first_page.status_code == 200
        assert first_page.json()["total"] == 2
        assert len(first_page.json()["items"]) == 1
        assert unread_count.json() == {"unread_count": 2}

        notification_id = first_page.json()["items"][0]["id"]
        mark_read = await owner_client.patch(
            f"/account/notifications/{notification_id}/read",
            headers=auth_headers(owner_token),
        )
        other_mark_read = await other_client.patch(
            f"/account/notifications/{notification_id}/read",
            headers=auth_headers(other_token),
        )
        mark_all_read = await owner_client.patch(
            "/account/notifications/read-all",
            headers=auth_headers(owner_token),
        )
        final_unread_count = await owner_client.get(
            "/account/notifications/unread-count",
            headers=auth_headers(owner_token),
        )
        other_notification = await other_client.get(
            "/account/notifications",
            headers=auth_headers(other_token),
        )

    assert mark_read.status_code == 200
    assert mark_read.json()["is_read"] is True
    assert other_mark_read.status_code == 404
    assert mark_all_read.status_code == 200
    assert mark_all_read.json()["updated_count"] == 1
    assert final_unread_count.json() == {"unread_count": 0}
    assert other_notification.status_code == 200
    assert [item["id"] for item in other_notification.json()["items"]] == [
        str(other_notification_id)
    ]


@pytest.mark.asyncio
async def test_user_can_update_email_digest_preference(client):
    token, _ = await register_and_login(client)
    headers = auth_headers(token)

    initial = await client.get(
        "/account/digest-preferences",
        headers=headers,
    )
    enabled = await client.patch(
        "/account/digest-preferences",
        headers=headers,
        json={"email_digest_enabled": True},
    )
    disabled = await client.patch(
        "/account/digest-preferences",
        headers=headers,
        json={"email_digest_enabled": False},
    )

    assert initial.status_code == 200
    assert initial.json() == {"email_digest_enabled": False}
    assert enabled.status_code == 200
    assert enabled.json() == {"email_digest_enabled": True}
    assert disabled.status_code == 200
    assert disabled.json() == {"email_digest_enabled": False}
