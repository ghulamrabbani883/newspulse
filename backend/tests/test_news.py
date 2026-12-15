import uuid
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.feed_cursor import decode_feed_cursor
from app.core.security import create_access_token
from app.main import app
from app.models.article import ArticleStatus
from app.models.topic import Topic
from app.models.user import User, UserRole
from app.repositories.articles import get_personalized_feed
from app.services.feed import build_feed_cache_key

BASE_URL = "http://test"


@pytest_asyncio.fixture
async def client():
    redis = app.state.redis

    async def clear_test_caches():
        for namespace in ("articles", "feeds"):
            keys = [
                key
                async for key in redis.scan_iter(
                    match=f"newspulse:cache:v2:{namespace}:*",
                    count=100,
                )
            ]

            generation_key = f"newspulse:cache:v2:{namespace}:generation"

            keys.append(generation_key)

            await redis.delete(*keys)

    await clear_test_caches()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url=BASE_URL,
    ) as test_client:
        yield test_client

    await clear_test_caches()


@pytest_asyncio.fixture
async def role_headers():
    """Create member, editor and admin users with valid access tokens."""
    users = {}

    async with AsyncSessionLocal() as session:
        for role in UserRole:
            user = User(
                email=f"{role.value}-{uuid.uuid4().hex}@example.com",
                password_hash="test-password-hash",
                display_name=f"Test {role.value.title()}",
                role=role.value,
            )
            session.add(user)
            users[role] = user

        await session.commit()

        headers = {
            role: {
                "Authorization": (
                    f"Bearer {create_access_token(user.id, token_version=user.token_version)}"
                )
            }
            for role, user in users.items()
        }

        return headers


def unique_slug(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex}"


async def create_publisher(
    client: AsyncClient,
    headers: dict,
    *,
    slug: str | None = None,
):
    return await client.post(
        "/publishers",
        headers=headers,
        json={
            "name": f"Publisher {uuid.uuid4().hex[:8]}",
            "slug": slug or unique_slug("publisher"),
            "description": "Test publisher",
            "website_url": "https://example.com",
        },
    )


async def create_topic(
    client: AsyncClient,
    headers: dict,
    *,
    slug: str | None = None,
):
    return await client.post(
        "/topics",
        headers=headers,
        json={
            "name": f"Topic {uuid.uuid4().hex[:8]}",
            "slug": slug or unique_slug("topic"),
            "description": "Test topic",
        },
    )


async def publish_test_article(
    client: AsyncClient,
    headers: dict,
    publisher_id: str,
    *,
    topic_ids: list[str] | None = None,
):
    article = await create_article(
        client,
        headers,
        publisher_id,
        topic_ids=topic_ids,
    )

    assert article.status_code == 201

    article_id = article.json()["id"]

    publish = await client.post(
        f"/articles/{article_id}/publish",
        headers=headers,
    )

    assert publish.status_code == 200

    return publish.json()


async def create_article(
    client: AsyncClient,
    headers: dict,
    publisher_id: str,
    *,
    topic_ids: list[str] | None = None,
    slug: str | None = None,
    language: str = "en",
):
    return await client.post(
        "/articles",
        headers=headers,
        json={
            "publisher_id": publisher_id,
            "title": f"Test article {uuid.uuid4().hex[:8]}",
            "slug": slug or unique_slug("article"),
            "summary": "Test article summary",
            "content": "This is test article content.",
            "source_url": "https://example.com/article",
            "image_url": None,
            "language": language,
            "topic_ids": topic_ids or [],
        },
    )


# -------------------------------------------------------------------
# Authorization
# -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_member_cannot_manage_news_resources(
    client,
    role_headers,
):
    member = role_headers[UserRole.MEMBER]

    publisher = await client.post(
        "/publishers",
        headers=member,
        json={
            "name": "Unauthorized Publisher",
            "slug": unique_slug("unauthorized-publisher"),
        },
    )

    topic = await client.post(
        "/topics",
        headers=member,
        json={
            "name": "Unauthorized Topic",
            "slug": unique_slug("unauthorized-topic"),
        },
    )

    article = await client.post(
        "/articles",
        headers=member,
        json={
            "publisher_id": str(uuid.uuid4()),
            "title": "Unauthorized Article",
            "slug": unique_slug("unauthorized-article"),
            "content": "Unauthorized content",
        },
    )

    assert publisher.status_code == 403
    assert topic.status_code == 403
    assert article.status_code == 403


@pytest.mark.asyncio
async def test_article_management_list_requires_editor_or_admin_and_filters_status(
    client,
    role_headers,
):
    admin = role_headers[UserRole.ADMIN]
    member = role_headers[UserRole.MEMBER]
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, admin)
    assert publisher.status_code == 201

    draft = await create_article(client, admin, publisher.json()["id"])
    assert draft.status_code == 201
    published = await publish_test_article(
        client,
        admin,
        publisher.json()["id"],
    )

    member_response = await client.get(
        "/articles/manage",
        headers=member,
    )
    assert member_response.status_code == 403

    admin_response = await client.get(
        "/articles/manage?limit=100",
        headers=admin,
    )
    editor_response = await client.get(
        "/articles/manage?limit=100",
        headers=editor,
    )
    assert admin_response.status_code == 200
    assert editor_response.status_code == 200

    admin_articles = {
        article["id"]: article["status"]
        for article in admin_response.json()["items"]
    }
    assert admin_articles[draft.json()["id"]] == ArticleStatus.DRAFT.value
    assert admin_articles[published["id"]] == ArticleStatus.PUBLISHED.value

    draft_response = await client.get(
        "/articles/manage?status=draft&limit=100",
        headers=admin,
    )
    assert draft_response.status_code == 200
    draft_ids = {
        article["id"] for article in draft_response.json()["items"]
    }
    assert draft.json()["id"] in draft_ids
    assert published["id"] not in draft_ids


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role",
    [UserRole.EDITOR, UserRole.ADMIN],
)
async def test_editor_and_admin_can_create_news_resources(
    client,
    role_headers,
    role,
):
    headers = role_headers[role]

    publisher = await create_publisher(client, headers)
    topic = await create_topic(client, headers)

    assert publisher.status_code == 201
    assert topic.status_code == 201

    article = await create_article(
        client,
        headers,
        publisher.json()["id"],
        topic_ids=[topic.json()["id"]],
    )

    assert article.status_code == 201
    assert article.json()["status"] == "draft"
    assert article.json()["publisher"]["id"] == publisher.json()["id"]
    assert len(article.json()["topics"]) == 1


# -------------------------------------------------------------------
# Publisher and topic management
# -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_public_publisher_list_only_returns_active_publishers(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]

    publisher = await create_publisher(client, editor)
    assert publisher.status_code == 201

    publisher_id = publisher.json()["id"]

    deactivation = await client.patch(
        f"/publishers/{publisher_id}",
        headers=editor,
        json={"is_active": False},
    )
    assert deactivation.status_code == 200

    response = await client.get("/publishers")

    assert response.status_code == 200
    assert publisher_id not in {item["id"] for item in response.json()}


@pytest.mark.asyncio
async def test_managed_publisher_list_includes_inactive_and_requires_editor_or_admin(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    member = role_headers[UserRole.MEMBER]

    publisher = await create_publisher(client, editor)
    assert publisher.status_code == 201
    publisher_id = publisher.json()["id"]

    deactivation = await client.patch(
        f"/publishers/{publisher_id}",
        headers=editor,
        json={"is_active": False},
    )
    assert deactivation.status_code == 200

    managed = await client.get("/publishers/manage", headers=editor)
    denied = await client.get("/publishers/manage", headers=member)

    assert managed.status_code == 200
    assert managed.json()["total"] >= 1
    assert publisher_id in {item["id"] for item in managed.json()["items"]}
    assert denied.status_code == 403


@pytest.mark.asyncio
async def test_topic_crud(client, role_headers):
    editor = role_headers[UserRole.EDITOR]

    created = await create_topic(client, editor)
    assert created.status_code == 201

    topic_id = created.json()["id"]
    updated_name = f"Updated Technology {uuid4().hex[:8]}"

    updated = await client.patch(
        f"/topics/{topic_id}",
        headers=editor,
        json={"name": updated_name},
    )

    assert updated.status_code == 200
    assert updated.json()["name"] == updated_name

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Topic).where(Topic.id == uuid.UUID(topic_id)))
        fetched_topic = result.scalar_one_or_none()

    assert fetched_topic is not None
    assert fetched_topic.name == updated_name


@pytest.mark.asyncio
async def test_public_topic_list_search_matches_name_slug_and_description(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    search_term = uuid.uuid4().hex
    topic = await client.post(
        "/topics",
        headers=editor,
        json={
            "name": f"Name-{search_term}",
            "slug": f"slug-{search_term}",
            "description": f"UniqueDescription-{search_term}",
        },
    )
    assert topic.status_code == 201

    by_name = await client.get(
        f"/topics?search=NAME-{search_term.upper()}",
    )
    by_slug = await client.get(
        f"/topics?search=slug-{search_term}",
    )
    by_description = await client.get(
        f"/topics?search=UniqueDescription-{search_term}",
    )

    assert by_name.status_code == 200
    assert by_slug.status_code == 200
    assert by_description.status_code == 200
    assert topic.json()["id"] in {item["id"] for item in by_name.json()}
    assert topic.json()["id"] in {item["id"] for item in by_slug.json()}
    assert topic.json()["id"] in {item["id"] for item in by_description.json()}


@pytest.mark.asyncio
async def test_duplicate_publisher_slug_returns_conflict(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    slug = unique_slug("duplicate-publisher")

    first = await create_publisher(client, editor, slug=slug)
    second = await create_publisher(client, editor, slug=slug)

    assert first.status_code == 201
    assert second.status_code == 409


@pytest.mark.asyncio
async def test_duplicate_topic_slug_returns_conflict(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    slug = unique_slug("duplicate-topic")

    first = await create_topic(client, editor, slug=slug)
    second = await create_topic(client, editor, slug=slug)

    assert first.status_code == 201
    assert second.status_code == 409


# -------------------------------------------------------------------
# Article creation and validation
# -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_article_rejects_unknown_publisher(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]

    response = await create_article(
        client,
        editor,
        str(uuid.uuid4()),
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_article_rejects_unknown_topic(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, editor)

    response = await create_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[str(uuid.uuid4())],
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_duplicate_article_slug_returns_conflict(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, editor)

    slug = unique_slug("duplicate-article")

    first = await create_article(
        client,
        editor,
        publisher.json()["id"],
        slug=slug,
    )

    second = await create_article(
        client,
        editor,
        publisher.json()["id"],
        slug=slug,
    )

    assert first.status_code == 201
    assert second.status_code == 409


@pytest.mark.asyncio
async def test_article_rejects_invalid_language(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, editor)

    response = await client.post(
        "/articles",
        headers=editor,
        json={
            "publisher_id": publisher.json()["id"],
            "title": "Invalid Language Article",
            "slug": unique_slug("invalid-language"),
            "content": "Some content",
            "language": "english",
        },
    )

    assert response.status_code == 422


# -------------------------------------------------------------------
# Publishing lifecycle
# -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_article_publishing_lifecycle(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, editor)

    article = await create_article(
        client,
        editor,
        publisher.json()["id"],
    )
    assert article.status_code == 201

    article_data = article.json()
    article_id = article_data["id"]
    slug = article_data["slug"]

    assert article_data["status"] == "draft"
    assert article_data["published_at"] is None

    # Draft articles must not be publicly visible.
    public_detail = await client.get(f"/articles/{slug}")
    assert public_detail.status_code == 404

    publish = await client.post(
        f"/articles/{article_id}/publish",
        headers=editor,
    )

    assert publish.status_code == 200
    assert publish.json()["status"] == "published"
    assert publish.json()["published_at"] is not None

    # Published articles are publicly visible.
    public_detail = await client.get(f"/articles/{slug}")
    assert public_detail.status_code == 200
    assert public_detail.json()["id"] == article_id

    # Publishing an already published article is invalid.
    publish_again = await client.post(
        f"/articles/{article_id}/publish",
        headers=editor,
    )
    assert publish_again.status_code == 422

    archive = await client.post(
        f"/articles/{article_id}/archive",
        headers=editor,
    )

    assert archive.status_code == 200
    assert archive.json()["status"] == "archived"

    # Archived articles must not be publicly visible.
    public_detail = await client.get(f"/articles/{slug}")
    assert public_detail.status_code == 404

    delete = await client.delete(
        f"/articles/{article_id}",
        headers=editor,
    )
    assert delete.status_code == 204


@pytest.mark.asyncio
async def test_draft_cannot_be_archived(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, editor)

    article = await create_article(
        client,
        editor,
        publisher.json()["id"],
    )

    response = await client.post(
        f"/articles/{article.json()['id']}/archive",
        headers=editor,
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_published_article_cannot_be_deleted_directly(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, editor)

    article = await create_article(
        client,
        editor,
        publisher.json()["id"],
    )

    article_id = article.json()["id"]

    publish = await client.post(
        f"/articles/{article_id}/publish",
        headers=editor,
    )
    assert publish.status_code == 200

    delete = await client.delete(
        f"/articles/{article_id}",
        headers=editor,
    )

    assert delete.status_code == 422


# -------------------------------------------------------------------
# Public article listing and filters
# -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_public_article_list_only_returns_published_articles(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, editor)

    draft = await create_article(
        client,
        editor,
        publisher.json()["id"],
    )

    published = await create_article(
        client,
        editor,
        publisher.json()["id"],
    )

    publish = await client.post(
        f"/articles/{published.json()['id']}/publish",
        headers=editor,
    )
    assert publish.status_code == 200

    response = await client.get("/articles")

    assert response.status_code == 200

    returned_ids = {item["id"] for item in response.json()["items"]}

    assert published.json()["id"] in returned_ids
    assert draft.json()["id"] not in returned_ids


@pytest.mark.asyncio
async def test_article_list_filters_by_publisher_topic_and_language(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]

    publisher_a = await create_publisher(client, editor)
    publisher_b = await create_publisher(client, editor)
    topic = await create_topic(client, editor)

    article_a = await create_article(
        client,
        editor,
        publisher_a.json()["id"],
        topic_ids=[topic.json()["id"]],
        language="en",
    )

    article_b = await create_article(
        client,
        editor,
        publisher_b.json()["id"],
        language="hi",
    )

    for article in (article_a, article_b):
        result = await client.post(
            f"/articles/{article.json()['id']}/publish",
            headers=editor,
        )
        assert result.status_code == 200

    by_publisher = await client.get(
        "/articles",
        params={"publisher_id": publisher_a.json()["id"]},
    )

    assert by_publisher.status_code == 200
    assert {item["id"] for item in by_publisher.json()["items"]} == {
        article_a.json()["id"]
    }

    by_topic = await client.get(
        "/articles",
        params={"topic_id": topic.json()["id"]},
    )

    assert by_topic.status_code == 200
    assert {item["id"] for item in by_topic.json()["items"]} == {article_a.json()["id"]}

    by_language = await client.get(
        "/articles",
        params={"language": "hi"},
    )

    assert by_language.status_code == 200
    language_items = by_language.json()["items"]

    assert article_b.json()["id"] in {item["id"] for item in language_items}

    assert all(item["language"] == "hi" for item in language_items)


@pytest.mark.asyncio
async def test_article_pagination(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, editor)

    article_ids = []

    for _ in range(3):
        article = await create_article(
            client,
            editor,
            publisher.json()["id"],
        )
        assert article.status_code == 201

        article_ids.append(article.json()["id"])

        publish = await client.post(
            f"/articles/{article.json()['id']}/publish",
            headers=editor,
        )
        assert publish.status_code == 200

    response = await client.get(
        "/articles",
        params={"limit": 2, "offset": 0},
    )

    assert response.status_code == 200
    assert response.json()["limit"] == 2
    assert response.json()["offset"] == 0
    assert len(response.json()["items"]) == 2


# -------------------------------------------------------------------
# Redis cache invalidation
# -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_publish_invalidates_cached_article_list(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, editor)

    article = await create_article(
        client,
        editor,
        publisher.json()["id"],
    )

    # Prime the cache while the article is still a draft.
    initial = await client.get("/articles")
    assert initial.status_code == 200

    initial_ids = {item["id"] for item in initial.json()["items"]}
    assert article.json()["id"] not in initial_ids

    # Publishing should invalidate the cached list.
    publish = await client.post(
        f"/articles/{article.json()['id']}/publish",
        headers=editor,
    )
    assert publish.status_code == 200

    refreshed = await client.get("/articles")

    refreshed_ids = {item["id"] for item in refreshed.json()["items"]}

    assert article.json()["id"] in refreshed_ids


@pytest.mark.asyncio
async def test_article_update_invalidates_cached_detail(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, editor)

    article = await create_article(
        client,
        editor,
        publisher.json()["id"],
    )

    article_id = article.json()["id"]
    slug = article.json()["slug"]

    publish = await client.post(
        f"/articles/{article_id}/publish",
        headers=editor,
    )
    assert publish.status_code == 200

    # Prime the detail cache.
    initial = await client.get(f"/articles/{slug}")
    assert initial.status_code == 200

    updated = await client.patch(
        f"/articles/{article_id}",
        headers=editor,
        json={"title": "Updated NewsPulse Article Title"},
    )

    assert updated.status_code == 200
    assert updated.json()["title"] == "Updated NewsPulse Article Title"

    refreshed = await client.get(f"/articles/{slug}")

    assert refreshed.status_code == 200
    assert refreshed.json()["title"] == "Updated NewsPulse Article Title"


@pytest.mark.asyncio
async def test_publisher_deactivation_hides_published_articles(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    publisher = await create_publisher(client, editor)

    article = await create_article(
        client,
        editor,
        publisher.json()["id"],
    )

    article_id = article.json()["id"]
    slug = article.json()["slug"]

    publish = await client.post(
        f"/articles/{article_id}/publish",
        headers=editor,
    )
    assert publish.status_code == 200

    # Prime public detail cache.
    detail = await client.get(f"/articles/{slug}")
    assert detail.status_code == 200

    deactivation = await client.patch(
        f"/publishers/{publisher.json()['id']}",
        headers=editor,
        json={"is_active": False},
    )

    assert deactivation.status_code == 200

    # Publisher update must invalidate dependent article caches.
    refreshed = await client.get(f"/articles/{slug}")
    assert refreshed.status_code == 404


# -------------------------------------------------------------------
# UUID and request validation
# -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_invalid_article_uuid_returns_422(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]

    response = await client.patch(
        "/articles/not-a-valid-uuid",
        headers=editor,
        json={"title": "Updated title"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_invalid_publisher_uuid_returns_422(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]

    response = await client.patch(
        "/publishers/not-a-valid-uuid",
        headers=editor,
        json={"name": "Updated Publisher"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_invalid_topic_uuid_returns_422(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]

    response = await client.patch(
        "/topics/not-a-valid-uuid",
        headers=editor,
        json={"name": "Updated Topic"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_user_can_list_followed_topics(client, role_headers):
    editor = role_headers[UserRole.EDITOR]
    member = role_headers[UserRole.MEMBER]

    topic = await create_topic(client, editor)
    topic_id = topic.json()["id"]

    followed = await client.put(
        f"/account/topics/{topic_id}",
        headers=member,
    )
    assert followed.status_code == 204

    response = await client.get(
        "/account/topics",
        headers=member,
    )

    assert response.status_code == 200
    assert topic_id in {item["id"] for item in response.json()}


@pytest.mark.asyncio
async def test_following_same_topic_twice_is_idempotent(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    member = role_headers[UserRole.MEMBER]

    topic = await create_topic(client, editor)
    topic_id = topic.json()["id"]

    first = await client.put(
        f"/account/topics/{topic_id}",
        headers=member,
    )
    second = await client.put(
        f"/account/topics/{topic_id}",
        headers=member,
    )

    assert first.status_code == 204
    assert second.status_code == 204

    response = await client.get(
        "/account/topics",
        headers=member,
    )

    matching_topics = [item for item in response.json() if item["id"] == topic_id]

    assert len(matching_topics) == 1


@pytest.mark.asyncio
async def test_users_cannot_see_each_others_topic_preferences(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    member = role_headers[UserRole.MEMBER]
    admin = role_headers[UserRole.ADMIN]

    topic = await create_topic(client, editor)
    topic_id = topic.json()["id"]

    followed = await client.put(
        f"/account/topics/{topic_id}",
        headers=member,
    )
    assert followed.status_code == 204

    member_topics = await client.get(
        "/account/topics",
        headers=member,
    )
    admin_topics = await client.get(
        "/account/topics",
        headers=admin,
    )

    assert topic_id in {item["id"] for item in member_topics.json()}
    assert topic_id not in {item["id"] for item in admin_topics.json()}


@pytest.mark.asyncio
async def test_user_can_unfollow_topic(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    member = role_headers[UserRole.MEMBER]

    topic = await create_topic(client, editor)
    topic_id = topic.json()["id"]

    await client.put(
        f"/account/topics/{topic_id}",
        headers=member,
    )

    response = await client.delete(
        f"/account/topics/{topic_id}",
        headers=member,
    )

    assert response.status_code == 204

    topics = await client.get(
        "/account/topics",
        headers=member,
    )

    assert topic_id not in {item["id"] for item in topics.json()}


@pytest.mark.asyncio
async def test_unfollowing_topic_twice_is_idempotent(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    member = role_headers[UserRole.MEMBER]

    topic = await create_topic(client, editor)
    topic_id = topic.json()["id"]

    first = await client.delete(
        f"/account/topics/{topic_id}",
        headers=member,
    )
    second = await client.delete(
        f"/account/topics/{topic_id}",
        headers=member,
    )

    assert first.status_code == 204
    assert second.status_code == 204


@pytest.mark.asyncio
async def test_following_unknown_topic_returns_404(
    client,
    role_headers,
):
    member = role_headers[UserRole.MEMBER]

    response = await client.put(
        f"/account/topics/{uuid4()}",
        headers=member,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_topic_preferences_require_authentication(client):
    response = await client.get("/account/topics")

    assert response.status_code == 401


async def create_feed_member():
    async with AsyncSessionLocal() as db:
        user = User(
            email=f"feed-member-{uuid.uuid4().hex}@example.com",
            password_hash="test-password-hash",
            display_name="Feed Test Member",
            role=UserRole.MEMBER.value,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

        user_id = user.id
        token = create_access_token(
            user_id,
            token_version=user.token_version,
        )

    return user_id, {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_personalized_feed_without_preferences_returns_general_feed(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    member_id, _ = await create_feed_member()

    publisher = await create_publisher(client, editor)
    topic = await create_topic(client, editor)

    article_with_topic = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[topic.json()["id"]],
    )

    article_without_topic = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
    )

    async with AsyncSessionLocal() as db:
        articles, _ = await get_personalized_feed(
            db,
            member_id,
            limit=100,
        )

    article_ids = {str(article.id) for article in articles}

    assert article_with_topic["id"] in article_ids
    assert article_without_topic["id"] in article_ids


@pytest.mark.asyncio
async def test_ranked_feed_excludes_articles_published_after_snapshot(
    client,
    role_headers,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.core.rate_limit_middleware.check_rate_limit",
        AsyncMock(return_value=(True, 1000, 0)),
    )
    editor = role_headers[UserRole.EDITOR]
    _, member_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)

    created_ids = set()

    for _ in range(3):
        article = await publish_test_article(
            client,
            editor,
            publisher.json()["id"],
        )
        created_ids.add(article["id"])

    # Capture the first page and its ranking snapshot.
    first_response = await client.get(
        "/feed",
        headers=member_headers,
        params={"limit": 1},
    )

    assert first_response.status_code == 200

    first_page = first_response.json()

    assert first_page["has_more"] is True
    assert first_page["next_cursor"] is not None

    first_ids = {article["id"] for article in first_page["items"]}

    # Publish a new article after the first page snapshot.
    late_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
    )

    assert late_article["id"] not in first_ids

    # Continue using the original snapshot cursor.
    cursor = first_page["next_cursor"]
    received_ids = set(first_ids)

    while cursor is not None:
        response = await client.get(
            "/feed",
            headers=member_headers,
            params={
                "limit": 1,
                "cursor": cursor,
            },
        )

        assert response.status_code == 200

        page = response.json()
        page_ids = {article["id"] for article in page["items"]}

        assert received_ids.isdisjoint(page_ids)
        assert late_article["id"] not in page_ids

        received_ids.update(page_ids)
        cursor = page["next_cursor"]

    assert created_ids.issubset(received_ids)


@pytest.mark.asyncio
async def test_personalized_feed_filters_by_followed_topic(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    member_id, member_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)
    followed_topic = await create_topic(client, editor)
    unrelated_topic = await create_topic(client, editor)

    followed_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[followed_topic.json()["id"]],
    )

    unrelated_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[unrelated_topic.json()["id"]],
    )

    follow = await client.put(
        f"/account/topics/{followed_topic.json()['id']}",
        headers=member_headers,
    )
    assert follow.status_code == 204

    async with AsyncSessionLocal() as db:
        articles, _ = await get_personalized_feed(
            db,
            member_id,
            limit=100,
        )

    article_ids = {str(article.id) for article in articles}

    assert followed_article["id"] in article_ids
    assert unrelated_article["id"] not in article_ids


@pytest.mark.asyncio
async def test_personalized_feed_multiple_topics_without_duplicates(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    member_id, member_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)
    topic_a = await create_topic(client, editor)
    topic_b = await create_topic(client, editor)

    article_a = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[topic_a.json()["id"]],
    )

    article_b = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[topic_b.json()["id"]],
    )

    article_both = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[
            topic_a.json()["id"],
            topic_b.json()["id"],
        ],
    )

    for topic in (topic_a, topic_b):
        response = await client.put(
            f"/account/topics/{topic.json()['id']}",
            headers=member_headers,
        )
        assert response.status_code == 204

    async with AsyncSessionLocal() as db:
        articles, _ = await get_personalized_feed(
            db,
            member_id,
            limit=100,
        )

    article_ids = [str(article.id) for article in articles]

    expected_ids = {
        article_a["id"],
        article_b["id"],
        article_both["id"],
    }

    assert expected_ids.issubset(set(article_ids))
    assert len(article_ids) == len(set(article_ids))


@pytest.mark.asyncio
async def test_personalized_feed_cursor_pagination(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    member_id, _ = await create_feed_member()

    publisher = await create_publisher(client, editor)

    for _ in range(3):
        await publish_test_article(
            client,
            editor,
            publisher.json()["id"],
        )

    async with AsyncSessionLocal() as db:
        first_page, has_more = await get_personalized_feed(
            db,
            member_id,
            limit=2,
        )

        assert len(first_page) == 2
        assert has_more is True

        last_article = first_page[-1]

        second_page, _ = await get_personalized_feed(
            db,
            member_id,
            limit=2,
            cursor_published_at=last_article.published_at,
            cursor_article_id=last_article.id,
        )

    first_ids = {article.id for article in first_page}
    second_ids = {article.id for article in second_page}

    assert first_ids.isdisjoint(second_ids)

    assert first_page == sorted(
        first_page,
        key=lambda article: (article.published_at, article.id),
        reverse=True,
    )


@pytest.mark.asyncio
async def test_personalized_feed_rejects_incomplete_cursor():
    async with AsyncSessionLocal() as db:
        with pytest.raises(ValueError):
            await get_personalized_feed(
                db,
                uuid.uuid4(),
                limit=20,
                cursor_published_at=None,
                cursor_article_id=uuid.uuid4(),
            )


@pytest.mark.asyncio
async def test_follow_topic_invalidates_cached_general_feed(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    _, member_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)
    followed_topic = await create_topic(client, editor)
    unrelated_topic = await create_topic(client, editor)

    followed_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[followed_topic.json()["id"]],
    )
    unrelated_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[unrelated_topic.json()["id"]],
    )

    # First request caches the general feed.
    general_feed = await client.get(
        "/feed",
        headers=member_headers,
        params={"limit": 100},
    )
    assert general_feed.status_code == 200

    general_ids = {article["id"] for article in general_feed.json()["items"]}
    assert followed_article["id"] in general_ids
    assert unrelated_article["id"] in general_ids

    # Following the topic must invalidate the cached general feed.
    follow = await client.put(
        f"/account/topics/{followed_topic.json()['id']}",
        headers=member_headers,
    )
    assert follow.status_code == 204

    personalized_feed = await client.get(
        "/feed",
        headers=member_headers,
        params={"limit": 100},
    )
    assert personalized_feed.status_code == 200

    personalized_ids = {article["id"] for article in personalized_feed.json()["items"]}
    assert followed_article["id"] in personalized_ids
    assert unrelated_article["id"] not in personalized_ids


@pytest.mark.asyncio
async def test_unfollow_topic_invalidates_cached_personalized_feed(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    _, member_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)
    followed_topic = await create_topic(client, editor)
    unrelated_topic = await create_topic(client, editor)

    followed_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[followed_topic.json()["id"]],
    )
    unrelated_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[unrelated_topic.json()["id"]],
    )

    follow = await client.put(
        f"/account/topics/{followed_topic.json()['id']}",
        headers=member_headers,
    )
    assert follow.status_code == 204

    # Cache the personalized feed.
    personalized_feed = await client.get(
        "/feed",
        headers=member_headers,
        params={"limit": 100},
    )
    assert personalized_feed.status_code == 200

    personalized_ids = {article["id"] for article in personalized_feed.json()["items"]}
    assert followed_article["id"] in personalized_ids
    assert unrelated_article["id"] not in personalized_ids

    # Unfollowing must invalidate the personalized feed cache.
    unfollow = await client.delete(
        f"/account/topics/{followed_topic.json()['id']}",
        headers=member_headers,
    )
    assert unfollow.status_code == 204

    general_feed = await client.get(
        "/feed",
        headers=member_headers,
        params={"limit": 100},
    )
    assert general_feed.status_code == 200

    general_ids = {article["id"] for article in general_feed.json()["items"]}
    assert followed_article["id"] in general_ids
    assert unrelated_article["id"] in general_ids


@pytest.mark.asyncio
async def test_feed_preferences_are_isolated_between_users(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    _, first_headers = await create_feed_member()
    _, second_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)
    topic_a = await create_topic(client, editor)
    topic_b = await create_topic(client, editor)

    article_a = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[topic_a.json()["id"]],
    )
    article_b = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[topic_b.json()["id"]],
    )

    # Both users initially receive the general feed.
    first_initial = await client.get(
        "/feed",
        headers=first_headers,
        params={"limit": 100},
    )
    second_initial = await client.get(
        "/feed",
        headers=second_headers,
        params={"limit": 100},
    )

    assert first_initial.status_code == 200
    assert second_initial.status_code == 200

    # Only the first user follows topic A.
    follow = await client.put(
        f"/account/topics/{topic_a.json()['id']}",
        headers=first_headers,
    )
    assert follow.status_code == 204

    first_feed = await client.get(
        "/feed",
        headers=first_headers,
        params={"limit": 100},
    )
    second_feed = await client.get(
        "/feed",
        headers=second_headers,
        params={"limit": 100},
    )

    assert first_feed.status_code == 200
    assert second_feed.status_code == 200

    first_ids = {article["id"] for article in first_feed.json()["items"]}
    second_ids = {article["id"] for article in second_feed.json()["items"]}

    assert article_a["id"] in first_ids
    assert article_b["id"] not in first_ids

    assert article_a["id"] in second_ids
    assert article_b["id"] in second_ids


@pytest.mark.asyncio
async def test_feed_requires_authentication(client):
    response = await client.get("/feed")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_feed_rejects_invalid_cursor(
    client,
    role_headers,
):
    member = role_headers[UserRole.MEMBER]

    response = await client.get(
        "/feed",
        headers=member,
        params={"cursor": "invalid-cursor"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid feed cursor."


@pytest.mark.asyncio
@pytest.mark.parametrize("limit", [0, 101, -1])
async def test_feed_rejects_invalid_limit(
    client,
    role_headers,
    limit,
):
    member = role_headers[UserRole.MEMBER]

    response = await client.get(
        "/feed",
        headers=member,
        params={"limit": limit},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_feed_api_cursor_pagination(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    _, member_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)

    created_article_ids = set()

    for _ in range(3):
        article = await publish_test_article(
            client,
            editor,
            publisher.json()["id"],
        )
        created_article_ids.add(article["id"])

    # Fetch the first page.
    first_response = await client.get(
        "/feed",
        headers=member_headers,
        params={"limit": 2},
    )

    assert first_response.status_code == 200

    first_page = first_response.json()

    assert len(first_page["items"]) == 2
    assert first_page["has_more"] is True
    assert first_page["next_cursor"] is not None

    seen_ids = {article["id"] for article in first_page["items"]}

    # Continue fetching pages until all newly created articles are found.
    cursor = first_page["next_cursor"]
    has_more = first_page["has_more"]

    while has_more and not created_article_ids.issubset(seen_ids):
        response = await client.get(
            "/feed",
            headers=member_headers,
            params={
                "limit": 2,
                "cursor": cursor,
            },
        )

        assert response.status_code == 200

        page = response.json()

        page_ids = {article["id"] for article in page["items"]}

        # No article should appear on multiple pages.
        assert seen_ids.isdisjoint(page_ids)

        seen_ids.update(page_ids)

        has_more = page["has_more"]
        cursor = page["next_cursor"]

        # Cursor must exist whenever another page is available.
        if has_more:
            assert cursor is not None
        else:
            assert cursor is None

    assert created_article_ids.issubset(seen_ids)


@pytest.mark.asyncio
async def test_feed_ranks_articles_by_topic_relevance(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    _, member_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)
    topic_a = await create_topic(client, editor)
    topic_b = await create_topic(client, editor)

    # This article matches both followed topics.
    highly_relevant_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[
            topic_a.json()["id"],
            topic_b.json()["id"],
        ],
    )

    # This newer article matches only one followed topic.
    less_relevant_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[topic_a.json()["id"]],
    )

    for topic in (topic_a, topic_b):
        response = await client.put(
            f"/account/topics/{topic.json()['id']}",
            headers=member_headers,
        )
        assert response.status_code == 204

    response = await client.get(
        "/feed",
        headers=member_headers,
        params={"limit": 100},
    )

    assert response.status_code == 200

    article_ids = [article["id"] for article in response.json()["items"]]

    assert highly_relevant_article["id"] in article_ids
    assert less_relevant_article["id"] in article_ids

    assert article_ids.index(highly_relevant_article["id"]) < article_ids.index(
        less_relevant_article["id"]
    )


@pytest.mark.asyncio
async def test_feed_ranks_less_common_topics_higher_when_relevance_is_equal(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    _, member_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)

    rare_topic = await create_topic(client, editor)
    common_topic = await create_topic(client, editor)

    # Create one article for the rare topic.
    rare_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[rare_topic.json()["id"]],
    )

    # Create ten articles for the common topic.
    common_articles = []

    for _ in range(10):
        article = await publish_test_article(
            client,
            editor,
            publisher.json()["id"],
            topic_ids=[common_topic.json()["id"]],
        )
        common_articles.append(article)

    # Follow both topics.
    for topic in (rare_topic, common_topic):
        response = await client.put(
            f"/account/topics/{topic.json()['id']}",
            headers=member_headers,
        )
        assert response.status_code == 204

    response = await client.get(
        "/feed",
        headers=member_headers,
        params={"limit": 100},
    )

    assert response.status_code == 200

    article_ids = [article["id"] for article in response.json()["items"]]

    # Both articles have equal topic relevance.
    # The rare-topic article should rank higher due to topic diversity,
    # even though it was published earlier.
    assert rare_article["id"] in article_ids
    assert common_articles[-1]["id"] in article_ids

    assert article_ids.index(rare_article["id"]) < article_ids.index(
        common_articles[-1]["id"]
    )


@pytest.mark.asyncio
async def test_feed_uses_recency_when_topic_relevance_is_equal(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    _, member_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)
    topic = await create_topic(client, editor)

    older_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[topic.json()["id"]],
    )

    newer_article = await publish_test_article(
        client,
        editor,
        publisher.json()["id"],
        topic_ids=[topic.json()["id"]],
    )

    follow = await client.put(
        f"/account/topics/{topic.json()['id']}",
        headers=member_headers,
    )
    assert follow.status_code == 204

    response = await client.get(
        "/feed",
        headers=member_headers,
        params={"limit": 100},
    )

    assert response.status_code == 200

    article_ids = [article["id"] for article in response.json()["items"]]

    assert article_ids.index(newer_article["id"]) < article_ids.index(
        older_article["id"]
    )


@pytest.mark.asyncio
async def test_feed_preserves_ranking_timestamp_across_pages(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    _, member_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)

    for _ in range(3):
        await publish_test_article(
            client,
            editor,
            publisher.json()["id"],
        )

    first_response = await client.get(
        "/feed",
        headers=member_headers,
        params={"limit": 1},
    )

    assert first_response.status_code == 200

    first_page = first_response.json()

    assert first_page["has_more"] is True
    assert first_page["next_cursor"] is not None

    first_cursor = decode_feed_cursor(first_page["next_cursor"])

    first_as_of = first_cursor[0]

    second_response = await client.get(
        "/feed",
        headers=member_headers,
        params={
            "limit": 1,
            "cursor": first_page["next_cursor"],
        },
    )

    assert second_response.status_code == 200

    second_page = second_response.json()

    assert second_page["next_cursor"] is not None

    second_cursor = decode_feed_cursor(second_page["next_cursor"])

    second_as_of = second_cursor[0]

    assert first_as_of == second_as_of


@pytest.mark.asyncio
async def test_ranked_feed_pagination_returns_all_articles_without_duplicates(
    client,
    role_headers,
):
    editor = role_headers[UserRole.EDITOR]
    _, member_headers = await create_feed_member()

    publisher = await create_publisher(client, editor)
    topic = await create_topic(client, editor)

    created_ids = set()

    for _ in range(5):
        article = await publish_test_article(
            client,
            editor,
            publisher.json()["id"],
            topic_ids=[topic.json()["id"]],
        )
        created_ids.add(article["id"])

    follow = await client.put(
        f"/account/topics/{topic.json()['id']}",
        headers=member_headers,
    )
    assert follow.status_code == 204

    cursor = None
    received_ids = []

    while True:
        params = {"limit": 2}

        if cursor is not None:
            params["cursor"] = cursor

        response = await client.get(
            "/feed",
            headers=member_headers,
            params=params,
        )

        assert response.status_code == 200

        page = response.json()

        received_ids.extend(article["id"] for article in page["items"])

        if not page["has_more"]:
            assert page["next_cursor"] is None
            break

        cursor = page["next_cursor"]
        assert cursor is not None

    assert len(received_ids) == len(set(received_ids))
    assert set(received_ids) == created_ids


# -------------------------------------------------------------------
# Feed cache key correctness
# -------------------------------------------------------------------


def test_feed_cache_key_is_stable_for_first_page():
    user_id = uuid4()

    first_key = build_feed_cache_key(user_id, 20, None)
    second_key = build_feed_cache_key(user_id, 20, None)

    assert first_key == second_key


def test_feed_cache_key_isolated_by_user():
    first_key = build_feed_cache_key(uuid4(), 20, None)
    second_key = build_feed_cache_key(uuid4(), 20, None)

    assert first_key != second_key


def test_feed_cache_key_isolated_by_page_size():
    user_id = uuid4()

    first_key = build_feed_cache_key(user_id, 20, None)
    second_key = build_feed_cache_key(user_id, 50, None)

    assert first_key != second_key


def test_feed_cache_key_isolated_by_cursor():
    user_id = uuid4()

    first_key = build_feed_cache_key(user_id, 20, "cursor-page-1")
    second_key = build_feed_cache_key(user_id, 20, "cursor-page-2")

    assert first_key != second_key


def test_feed_cache_key_does_not_expose_cursor():
    user_id = uuid4()
    cursor = "sensitive-cursor-value"

    cache_key = build_feed_cache_key(user_id, 20, cursor)

    assert cursor not in cache_key
    assert cache_key.startswith(f"feed:v1:user:{user_id}:")
