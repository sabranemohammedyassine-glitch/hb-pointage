from typing import Literal

from pydantic import BaseModel, Field


class WebLoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class MobileLoginIn(BaseModel):
    login: str = Field(min_length=1, max_length=64)
    pin: str = Field(min_length=1, max_length=64)
    device_uid: str = Field(min_length=8, max_length=128)
    device_model: str | None = Field(default=None, max_length=128)


class RefreshIn(BaseModel):
    # Mobile sends it in the body; the web client relies on the httpOnly cookie instead.
    refresh_token: str | None = None


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=256)


class MeOut(BaseModel):
    kind: Literal["user", "employee"]
    id: int
    full_name: str
    email: str | None
    company_id: int | None
    roles: list[str]
    employee_id: int | None


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    # Returned only to mobile clients; web clients get an httpOnly cookie.
    refresh_token: str | None = None
    me: MeOut
