from datetime import datetime

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)
    totp_code: str = Field(pattern=r"^\d{6}$")


class LoginOut(BaseModel):
    csrf_token: str
    expires_at: datetime


class AdminMeOut(BaseModel):
    email: str
