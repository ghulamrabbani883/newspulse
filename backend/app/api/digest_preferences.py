from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DatabaseSession
from app.schemas.digest import (
    DigestPreferenceResponse,
    DigestPreferenceUpdate,
)

router = APIRouter(
    prefix="/account/digest-preferences",
    tags=["Digest Preferences"],
)


@router.get("", response_model=DigestPreferenceResponse)
async def get_digest_preferences(
    current_user: CurrentUser,
):
    return current_user


@router.patch("", response_model=DigestPreferenceResponse)
async def update_digest_preferences(
    payload: DigestPreferenceUpdate,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    current_user.email_digest_enabled = payload.email_digest_enabled

    await db.commit()
    await db.refresh(current_user)

    return current_user
