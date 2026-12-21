from typing import Literal

from pydantic import BaseModel


class HealthOut(BaseModel):
    status: Literal["ok"]
    version: str


class ReadinessOut(BaseModel):
    status: Literal["ready", "unavailable"]
    version: str
    database: Literal["ok", "unreachable"]
