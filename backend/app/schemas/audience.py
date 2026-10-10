
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class AudienceMemberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    age: int | None = Field(default=None, ge=0, le=120)
    gender: str | None = Field(default=None, max_length=30)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)

    preferred_language: str = Field(
        default="English",
        max_length=50,
    )

    occupation: str | None = Field(default=None, max_length=100)

    organization_department: str | None = Field(
        default=None,
        max_length=100,
    )

    preferred_channel: str = Field(
        default="SMS",
        max_length=30,
    )

    consent_status: bool = False


class AudienceMemberResponse(AudienceMemberCreate):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)