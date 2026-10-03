from fastapi import APIRouter, Cookie, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import Principal, current_principal
from app.core.errors import ApiError
from app.modules.auth import service
from app.modules.auth.schemas import (
    ChangePasswordIn,
    MeOut,
    MobileLoginIn,
    RefreshIn,
    TokenOut,
    WebLoginIn,
)

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "refresh_token"
COOKIE_PATH = "/api/v1/auth"


def _set_refresh_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=settings.jwt_refresh_ttl,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="strict",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH)


@router.post("/login", response_model=TokenOut)
def web_login(body: WebLoginIn, response: Response, db: Session = Depends(get_db)) -> TokenOut:
    """Web login (FR-AUT-01). The refresh token is set as an httpOnly cookie."""
    tokens = service.web_login(db, body.email, body.password)
    _set_refresh_cookie(response, tokens.refresh_token)
    return TokenOut(access_token=tokens.access_token, expires_in=tokens.expires_in, me=tokens.me)


@router.post("/mobile/login", response_model=TokenOut)
def mobile_login(body: MobileLoginIn, db: Session = Depends(get_db)) -> TokenOut:
    """Android login with the mobile identifier and PIN (FR-AUT-02)."""
    tokens = service.mobile_login(db, body.login, body.pin, body.device_uid, body.device_model)
    return TokenOut(
        access_token=tokens.access_token,
        expires_in=tokens.expires_in,
        refresh_token=tokens.refresh_token,
        me=tokens.me,
    )


@router.post("/refresh", response_model=TokenOut)
def refresh(
    response: Response,
    body: RefreshIn | None = None,
    cookie_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
    db: Session = Depends(get_db),
) -> TokenOut:
    """Rotates the refresh token (body for mobile, cookie for web)."""
    from_body = body is not None and body.refresh_token is not None
    raw = body.refresh_token if from_body and body else cookie_token
    if not raw:
        raise ApiError(401, "INVALID_REFRESH_TOKEN", "Missing refresh token")
    tokens = service.refresh(db, raw)
    if from_body:
        return TokenOut(
            access_token=tokens.access_token,
            expires_in=tokens.expires_in,
            refresh_token=tokens.refresh_token,
            me=tokens.me,
        )
    _set_refresh_cookie(response, tokens.refresh_token)
    return TokenOut(access_token=tokens.access_token, expires_in=tokens.expires_in, me=tokens.me)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    body: RefreshIn | None = None,
    cookie_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
    db: Session = Depends(get_db),
) -> Response:
    service.logout(db, (body.refresh_token if body else None) or cookie_token)
    response.status_code = status.HTTP_204_NO_CONTENT
    _clear_refresh_cookie(response)
    return response


@router.get("/me", response_model=MeOut)
def me(principal: Principal = Depends(current_principal)) -> MeOut:
    return service.me_of_principal(principal)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: ChangePasswordIn,
    principal: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
) -> Response:
    if principal.kind != "user":
        raise ApiError(403, "FORBIDDEN", "Forbidden", "Web accounts only")
    service.change_password(db, principal, body.current_password, body.new_password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
