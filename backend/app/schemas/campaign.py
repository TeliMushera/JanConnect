from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


CampaignType = Literal[
    "Awareness",
    "Emergency Alert",
    "Educational",
    "Organizational Announcement",
]
CampaignPriority = Literal["Low", "Normal", "High"]
CampaignStatus = Literal[
    "Draft",
    "In Review",
    "Approved",
    "Scheduled",
    "Running",
    "Completed",
    "Failed",
    "Cancelled",
]
CampaignRecurrence = Literal["daily", "weekly"]


def _validate_schedule(start_date: datetime | None, end_date: datetime | None) -> None:
    if start_date and end_date and start_date.replace(tzinfo=None) > end_date.replace(tzinfo=None):
        raise ValueError("End date must be on or after the start date.")


class CampaignCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    campaign_type: CampaignType
    objective: str | None = None
    target_segments: list[int] = Field(default_factory=list)
    channels: list[str] = Field(default_factory=list)
    priority: CampaignPriority = "Normal"
    created_by: int | None = Field(default=None, gt=0)
    start_date: datetime | None = None
    end_date: datetime | None = None
    schedule_timezone: str = Field(default="UTC", max_length=64)
    recurrence: CampaignRecurrence | None = None
    status: CampaignStatus = "Draft"

    @model_validator(mode="after")
    def validate_schedule(self):
        _validate_schedule(self.start_date, self.end_date)
        return self


class CampaignUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    campaign_type: CampaignType | None = None
    objective: str | None = None
    target_segments: list[int] | None = None
    channels: list[str] | None = None
    priority: CampaignPriority | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    schedule_timezone: str | None = Field(default=None, max_length=64)
    recurrence: CampaignRecurrence | None = None
    status: CampaignStatus | None = None

    @model_validator(mode="after")
    def validate_schedule(self):
        _validate_schedule(self.start_date, self.end_date)
        return self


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
    schedule_timezone: str = "UTC"
    recurrence: CampaignRecurrence | None = None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
