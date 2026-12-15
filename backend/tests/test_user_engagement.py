import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import update

from app.core.database import AsyncSessionLocal
from app.core.security import create_access_token
from app.main import app
from app.models.publisher import Publisher
from app.models.user import User, UserRole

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


def csrf_headers(client: AsyncClient) -> dict[str, str]:
    token = client.cookies.get("newspulse_csrf")
    assert token
    return {"X-CSRF-Token": token}


async def create_member(client: AsyncClient) -> str:
    email = f"engagement-{uuid.uuid4().hex}@example.com"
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
    return login.json()["access_token"]


async def create_editor_headers() -> dict[str, str]:
    async with AsyncSessionLocal() as session:
        editor = User(
            email=f"engagement-editor-{uuid.uuid4().hex}@example.com",
            password_hash="test-password-hash",
            display_name="Engagement Test Editor",
            role=UserRole.EDITOR.value,
        )
        session.add(editor)
        await session.commit()
        await session.refresh(editor)

        return auth_headers(
            create_access_token(
                editor.id,
                token_version=editor.token_version,
            )
        )


async def create_article(
    client: AsyncClient,
    editor_headers: dict[str, str],
    *,
    publish: bool,
) -> tuple[str, str]:
    publisher_response = await client.post(
        "/publishers",
        headers=editor_headers,
        json={
            "name": f"Engagement Publisher {uuid.uuid4().hex[:8]}",
            "slug": f"engagement-publisher-{uuid.uuid4().hex}",
            "website_url": "https://example.com",
        },
    )
    assert publisher_response.status_code == 201

    article_response = await client.post(
        "/articles",
        headers=editor_headers,
        json={
            "publisher_id": publisher_response.json()["id"],
            "title": f"Engagement test {uuid.uuid4().hex[:8]}",
            "slug": f"engagement-article-{uuid.uuid4().hex}",
            "content": "Article body for engagement API tests.",
            "language": "en",
        },
    )
    assert article_response.status_code == 201
    article_id = article_response.json()["id"]

    if publish:
        publish_response = await client.post(
            f"/articles/{article_id}/publish",
            headers=editor_headers,
        )
        assert publish_response.status_code == 200

    return article_id, publisher_response.json()["id"]


@pytest.mark.asyncio
async def test_article_engagement_is_idempotent_and_user_scoped(client):
    editor_headers = await create_editor_headers()
    article_id, _ = await create_article(client, editor_headers, publish=True)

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
        owner_token = await create_member(owner_client)
        other_token = await create_member(other_client)
        write_headers = {
            **auth_headers(owner_token),
            **csrf_headers(owner_client),
        }

        for _ in range(2):
            read_response = await owner_client.post(
                f"/account/articles/{article_id}/read",
                headers=write_headers,
            )
            bookmark_response = await owner_client.put(
                f"/account/bookmarks/{article_id}",
                headers=write_headers,
            )
            assert read_response.status_code == 204
            assert bookmark_response.status_code == 204

        owner_status = await owner_client.get(
            f"/account/bookmarks/{article_id}",
            headers=auth_headers(owner_token),
        )
        owner_bookmarks = await owner_client.get(
            "/account/bookmarks",
            headers=auth_headers(owner_token),
        )
        owner_stats = await owner_client.get(
            "/account/stats",
            headers=auth_headers(owner_token),
        )

        other_status = await other_client.get(
            f"/account/bookmarks/{article_id}",
            headers=auth_headers(other_token),
        )
        other_bookmarks = await other_client.get(
            "/account/bookmarks",
            headers=auth_headers(other_token),
        )
        remove_response = await owner_client.delete(
            f"/account/bookmarks/{article_id}",
            headers=write_headers,
        )
        remove_again_response = await owner_client.delete(
            f"/account/bookmarks/{article_id}",
            headers=write_headers,
        )
        removed_status = await owner_client.get(
            f"/account/bookmarks/{article_id}",
            headers=auth_headers(owner_token),
        )
        removed_bookmarks = await owner_client.get(
            "/account/bookmarks",
            headers=auth_headers(owner_token),
        )

    assert owner_status.status_code == 200
    assert owner_status.json() == {"is_bookmarked": True}
    assert owner_bookmarks.status_code == 200
    assert [item["id"] for item in owner_bookmarks.json()] == [article_id]
    assert owner_stats.status_code == 200
    assert owner_stats.json()["articles_read"] == 1
    assert owner_stats.json()["saved_stories"] == 1

    assert other_status.status_code == 200
    assert other_status.json() == {"is_bookmarked": False}
    assert other_bookmarks.status_code == 200
    assert other_bookmarks.json() == []
    assert remove_response.status_code == 204
    assert remove_again_response.status_code == 204
    assert removed_status.status_code == 200
    assert removed_status.json() == {"is_bookmarked": False}
    assert removed_bookmarks.status_code == 200
    assert removed_bookmarks.json() == []


@pytest.mark.asyncio
async def test_unpublished_articles_cannot_be_read_or_bookmarked(client):
    editor_headers = await create_editor_headers()
    draft_article_id, _ = await create_article(
        client,
        editor_headers,
        publish=False,
    )
    inactive_article_id, inactive_publisher_id = await create_article(
        client,
        editor_headers,
        publish=True,
    )

    async with AsyncSessionLocal() as session:
        await session.execute(
            update(Publisher)
            .where(Publisher.id == uuid.UUID(inactive_publisher_id))
            .values(is_active=False)
        )
        await session.commit()

    user_token = await create_member(client)
    write_headers = {
        **auth_headers(user_token),
        **csrf_headers(client),
    }

    for article_id in (draft_article_id, inactive_article_id):
        read_response = await client.post(
            f"/account/articles/{article_id}/read",
            headers=write_headers,
        )
        bookmark_response = await client.put(
            f"/account/bookmarks/{article_id}",
            headers=write_headers,
        )
        status_response = await client.get(
            f"/account/bookmarks/{article_id}",
            headers=auth_headers(user_token),
        )

        assert read_response.status_code == 404
        assert bookmark_response.status_code == 404
        assert status_response.status_code == 404

    stats_response = await client.get(
        "/account/stats",
        headers=auth_headers(user_token),
    )

    assert stats_response.status_code == 200
    assert stats_response.json()["articles_read"] == 0
    assert stats_response.json()["saved_stories"] == 0


@pytest.mark.asyncio
async def test_article_engagement_writes_require_csrf(client):
    editor_headers = await create_editor_headers()
    article_id, _ = await create_article(client, editor_headers, publish=True)
    user_token = await create_member(client)

    response = await client.put(
        f"/account/bookmarks/{article_id}",
        headers=auth_headers(user_token),
    )

    assert response.status_code == 403
