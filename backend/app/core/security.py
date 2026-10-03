"""Password/PIN hashing and tokens (DE-SEC-01, DE-SEC-02)."""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

_hasher = PasswordHasher()  # Argon2id with library defaults

# Verified against when the account does not exist, so timing does not reveal valid logins.
_DUMMY_HASH = _hasher.hash("dummy-password-for-timing")

PrincipalKind = Literal["user", "employee"]


def hash_secret(secret: str) -> str:
    return _hasher.hash(secret)


def verify_secret(secret: str, hashed: str | None) -> bool:
    try:
        return _hasher.verify(hashed or _DUMMY_HASH, secret) and hashed is not None
    except (VerificationError, InvalidHashError):
        return False


@dataclass(frozen=True)
class AccessClaims:
    sub: int
    kind: PrincipalKind
    company_id: int | None
    roles: list[str]
    device_id: int | None = None


def create_access_token(claims: AccessClaims) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(claims.sub),
        "kind": claims.kind,
        "company_id": claims.company_id,
        "roles": claims.roles,
        "iat": now,
        "exp": now + timedelta(seconds=settings.jwt_access_ttl),
        "typ": "access",
    }
    if claims.device_id is not None:
        payload["did"] = claims.device_id
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> AccessClaims:
    """Raises jwt.PyJWTError on any invalid/expired token."""
    settings = get_settings()
    data = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if data.get("typ") != "access":
        raise jwt.InvalidTokenError("not an access token")
    return AccessClaims(
        sub=int(data["sub"]),
        kind=data["kind"],
        company_id=data.get("company_id"),
        roles=list(data.get("roles", [])),
        device_id=data.get("did"),
    )


def new_refresh_token() -> str:
    """Opaque refresh token; only its hash is stored."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def generate_pin(length: int = 6) -> str:
    return "".join(secrets.choice("0123456789") for _ in range(length))
