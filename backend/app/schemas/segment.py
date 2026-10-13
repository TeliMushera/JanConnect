from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class SegmentRule(BaseModel):
    field: str
    operator: str
    value: Any = None


class SegmentRules(BaseModel):
    logic: Literal["AND", "OR"] = "AND"
    rules: list[SegmentRule] = Field(default_factory=list)


class SegmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    filter_rules: SegmentRules


class SegmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    filter_rules: SegmentRules | None = None


class SegmentResponse(BaseModel):
    id: int
    name: str
    description: str | None = None
    filter_rules: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SegmentPreviewRequest(BaseModel):
    filter_rules: SegmentRules
    sample_size: int = Field(default=5, ge=1, le=50)


class SegmentPreviewResponse(BaseModel):
    member_count: int
    sample_members: list[dict[str, Any]]


class SegmentMembersResponse(BaseModel):
    total: int
    page: int
    page_size: int
    members: list[dict[str, Any]]