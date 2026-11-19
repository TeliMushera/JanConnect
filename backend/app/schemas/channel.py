from typing import Literal

from pydantic import BaseModel, Field


class ChannelUpdate(BaseModel):
    enabled: bool
    mode: Literal["mock", "live"] = "mock"
    config: dict[str, str | int | bool | None] = Field(default_factory=dict)


class ChannelTest(BaseModel):
    recipient: str = Field(min_length=3, max_length=4096)
    message: str | None = Field(default=None, max_length=500)