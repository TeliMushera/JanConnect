from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class CampaignCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    campaign_type: str
    objective: str | None = None
    target_segments: list[int] = []
    channels: list[str] = []
    priority: str = "Normal"
    created_by: int
    start_date: datetime | None = None
    end_date: datetime | None = None
    status: str = "Draft"


class CampaignUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    campaign_type: str | None = None
    objective: str | None = None
    target_segments: list[int] | None = None
    channels: list[str] | None = None
    priority: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    status: str | None = None


class CampaignResponse(BaseModel):
    id: int
    title: str
    description: str | None
    campaign_type: str
    objective: str | None
    target_segments: list
    channels: list
    priority: str
    created_by: int
    start_date: datetime | None
    end_date: datetime | None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
