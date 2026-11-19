from datetime import datetime, timezone
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.campaign import Campaign
from app.models.user import User
from app.routers.auth import require_role
from app.services.messaging import build_preview

router = APIRouter(prefix="/campaigns", tags=["Campaign scheduling"])
scheduling_roles = require_role("Admin", "Campaign Manager")


class ScheduleRequest(BaseModel):
    send_at: datetime
    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    recurrence: Literal["daily", "weekly"] | None = None


def _campaign_or_404(db: Session, campaign_id: int) -> Campaign:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return campaign


@router.post("/{campaign_id}/schedule")
def schedule_campaign(
    campaign_id: int,
    payload: ScheduleRequest,
    db: Session = Depends(get_db),
    user: User = Depends(scheduling_roles),
):
    campaign = _campaign_or_404(db, campaign_id)
    if campaign.status not in {"Approved", "Scheduled"}:
        raise HTTPException(status_code=409, detail="Only approved campaigns can be scheduled.")

    try:
        zone = ZoneInfo(payload.timezone)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(status_code=422, detail="Unknown time zone.") from exc

    scheduled = payload.send_at
    scheduled = (
        scheduled.replace(tzinfo=zone)
        if scheduled.tzinfo is None
        else scheduled.astimezone(zone)
    )
    if scheduled <= datetime.now(zone):
        raise HTTPException(status_code=422, detail="Send time must be in the future.")

    preview = build_preview(db, campaign)
    if not preview["can_send"]:
        raise HTTPException(
            status_code=409,
            detail=" ".join(preview["blockers"]),
        )

    campaign.start_date = scheduled.astimezone(timezone.utc).replace(tzinfo=None)
    campaign.schedule_timezone = payload.timezone
    campaign.recurrence = payload.recurrence
    campaign.status = "Scheduled"
    db.commit()
    db.refresh(campaign)
    return {
        "campaign_id": campaign.id,
        "status": campaign.status,
        "send_at": campaign.start_date.replace(tzinfo=timezone.utc),
        "timezone": campaign.schedule_timezone,
        "recurrence": campaign.recurrence,
    }


@router.post("/{campaign_id}/pause")
def pause_campaign(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(scheduling_roles),
):
    campaign = _campaign_or_404(db, campaign_id)
    if campaign.status != "Scheduled":
        raise HTTPException(status_code=409, detail="Only scheduled campaigns can be paused.")
    campaign.status = "Approved"
    campaign.start_date = None
    campaign.recurrence = None
    db.commit()
    return {"campaign_id": campaign.id, "status": campaign.status}


@router.post("/{campaign_id}/cancel")
def cancel_campaign(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(scheduling_roles),
):
    campaign = _campaign_or_404(db, campaign_id)
    if campaign.status != "Scheduled":
        raise HTTPException(
            status_code=409,
            detail="Only scheduled campaigns can be cancelled before delivery.",
        )
    campaign.status = "Cancelled"
    campaign.start_date = None
    campaign.recurrence = None
    db.commit()
    return {"campaign_id": campaign.id, "status": campaign.status}


@router.get("/scheduled")
def list_scheduled_campaigns(
    db: Session = Depends(get_db),
    user: User = Depends(scheduling_roles),
):
    campaigns = (
        db.query(Campaign)
        .filter(Campaign.status.in_(("Scheduled", "Running")))
        .order_by(Campaign.start_date.asc(), Campaign.created_at.desc())
        .all()
    )
    return [
        {
            "id": campaign.id,
            "title": campaign.title,
            "status": campaign.status,
            "send_at": campaign.start_date,
            "timezone": campaign.schedule_timezone,
            "recurrence": campaign.recurrence,
            "channels": campaign.channels or [],
        }
        for campaign in campaigns
    ]
