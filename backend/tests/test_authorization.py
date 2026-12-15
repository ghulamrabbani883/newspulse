import uuid

import pytest
from fastapi import HTTPException

from app.api.dependencies import require_roles
from app.models.user import User, UserRole


def create_test_user(role: UserRole) -> User:
    return User(
        id=uuid.uuid4(),
        email=f"{uuid.uuid4().hex}@example.com",
        password_hash="test-hash",
        role=role.value,
        is_active=True,
    )


@pytest.mark.asyncio
async def test_member_cannot_access_editor_resource():
    member = create_test_user(UserRole.MEMBER)

    authorize = require_roles(UserRole.EDITOR, UserRole.ADMIN)

    with pytest.raises(HTTPException) as exc_info:
        await authorize(member)

    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_editor_can_access_editor_resource():
    editor = create_test_user(UserRole.EDITOR)

    authorize = require_roles(UserRole.EDITOR, UserRole.ADMIN)

    result = await authorize(editor)

    assert result is editor


@pytest.mark.asyncio
async def test_admin_can_access_editor_resource():
    admin = create_test_user(UserRole.ADMIN)

    authorize = require_roles(UserRole.EDITOR, UserRole.ADMIN)

    result = await authorize(admin)

    assert result is admin


@pytest.mark.asyncio
async def test_only_admin_can_access_admin_resource():
    editor = create_test_user(UserRole.EDITOR)
    admin = create_test_user(UserRole.ADMIN)

    authorize = require_roles(UserRole.ADMIN)

    with pytest.raises(HTTPException) as exc_info:
        await authorize(editor)

    assert exc_info.value.status_code == 403

    result = await authorize(admin)

    assert result is admin


def test_role_dependency_requires_at_least_one_role():
    with pytest.raises(ValueError):
        require_roles()
