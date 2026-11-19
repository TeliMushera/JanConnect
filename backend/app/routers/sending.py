from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.campaign import Campaign
from app.models.user import User
from app.routers.auth import get_current_user, require_role
from app.services import messaging

router = APIRouter(prefix="/campaigns", tags=["Campaign sending"])


def _get_campaign(db: Session, campaign_id: int) -> Campaign:
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return campaign


@router.get("/{campaign_id}/send/preview")
def preview_send(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return messaging.build_preview(db, _get_campaign(db, campaign_id))


@router.post("/{campaign_id}/send", status_code=202)
def send_campaign(
    campaign_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin", "Campaign Manager")),
):
    campaign = _get_campaign(db, campaign_id)
    result = messaging.prepare_send(db, campaign)
    background_tasks.add_task(messaging.dispatch_campaign, campaign.id)
    return result


@router.get("/{campaign_id}/send/progress")
def send_progress(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return messaging.get_progress(db, _get_campaign(db, campaign_id))