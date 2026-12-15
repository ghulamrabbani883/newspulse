import hmac

from fastapi import APIRouter, Cookie, Header, HTTPException, Response, status
from sqlalchemy import select

from app.api.dependencies import CurrentUser, DatabaseSession
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_csrf_token,
    verify_csrf_token,
)
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    TokenResponse,
    UserRegister,
    UserResponse,
)
from app.services.auth import (
    EmailAlreadyRegisteredError,
    authenticate_user,
    register_user,
)
from app.services.sessions import (
    InvalidRefreshTokenError,
    RefreshTokenReuseError,
    create_refresh_session,
    revoke_refresh_session,
    rotate_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])

REFRESH_COOKIE_NAME = "newspulse_refresh"
CSRF_COOKIE_NAME = "newspulse_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"


def is_production() -> bool:
    return settings.environment.lower() in {"production", "prod"}


def validate_csrf(
    csrf_cookie: str | None,
    csrf_header: str | None,
) -> None:
    """Validate the signed double-submit CSRF token."""
    if not csrf_cookie or not csrf_header:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token missing.",
        )

    if not hmac.compare_digest(csrf_cookie, csrf_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token mismatch.",
        )

    if not verify_csrf_token(csrf_cookie):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid CSRF token.",
        )


def set_csrf_cookie(response: Response) -> None:
    """Issue a JavaScript-readable CSRF cookie."""
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=create_csrf_token(),
        httponly=False,
        secure=is_production(),
        samesite="lax",
        path="/",
        max_age=settings.jwt_refresh_token_expire_days * 24 * 60 * 60,
    )


def clear_auth_cookies(response: Response) -> None:
    """Clear authentication cookies using matching cookie attributes."""
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=is_production(),
        samesite="lax",
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path="/",
        httponly=False,
        secure=is_production(),
        samesite="lax",
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: UserRegister,
    db: DatabaseSession,
):
    try:
        return await register_user(db, payload)
    except EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: DatabaseSession,
):
    user = await authenticate_user(
        db,
        str(payload.email),
        payload.password,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        user.id,
        token_version=user.token_version,
    )

    refresh_token, _ = await create_refresh_session(
        db=db,
        user_id=user.id,
    )

    await db.commit()

    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=is_production(),
        samesite="lax",
        path="/",
        max_age=settings.jwt_refresh_token_expire_days * 24 * 60 * 60,
    )

    set_csrf_cookie(response)

    return TokenResponse(
        access_token=access_token,
        expires_in=settings.jwt_access_token_expire_minutes * 60,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_access_token(
    response: Response,
    db: DatabaseSession,
    refresh_token: str | None = Cookie(
        default=None,
        alias=REFRESH_COOKIE_NAME,
    ),
    csrf_cookie: str | None = Cookie(
        default=None,
        alias=CSRF_COOKIE_NAME,
    ),
    csrf_header: str | None = Header(
        default=None,
        alias=CSRF_HEADER_NAME,
    ),
):
    if refresh_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    validate_csrf(csrf_cookie, csrf_header)

    try:
        new_refresh_token, user_id = await rotate_refresh_token(
            db,
            refresh_token,
        )
    except (InvalidRefreshTokenError, RefreshTokenReuseError):
        clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        ) from None

    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=new_refresh_token,
        httponly=True,
        secure=is_production(),
        samesite="lax",
        path="/",
        max_age=settings.jwt_refresh_token_expire_days * 24 * 60 * 60,
    )

    set_csrf_cookie(response)
    user_result = await db.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()

    if user is None or not user.is_active:
        clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    return TokenResponse(
        access_token=create_access_token(
            user.id,
            token_version=user.token_version,
        ),
        expires_in=settings.jwt_access_token_expire_minutes * 60,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    db: DatabaseSession,
    refresh_token: str | None = Cookie(
        default=None,
        alias=REFRESH_COOKIE_NAME,
    ),
    csrf_cookie: str | None = Cookie(
        default=None,
        alias=CSRF_COOKIE_NAME,
    ),
    csrf_header: str | None = Header(
        default=None,
        alias=CSRF_HEADER_NAME,
    ),
) -> None:
    if refresh_token is not None:
        validate_csrf(csrf_cookie, csrf_header)
        await revoke_refresh_session(db, refresh_token)

    clear_auth_cookies(response)


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: CurrentUser):
    return current_user
