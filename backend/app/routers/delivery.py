from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.campaign import Campaign
from app.models.message import Message
from app.models.user import User
from app.routers.auth import require_role
from app.services import messaging

router = APIRouter(tags=["Delivery tracking"])
MAX_ATTEMPTS = 3
delivery_roles = require_role("Admin", "Campaign Manager")


@router.get("/campaigns/{campaign_id}/delivery")
def campaign_delivery(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(delivery_roles),
):
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    counts = dict(
        db.query(Message.status, func.count(Message.id))
        .filter(Message.campaign_id == campaign_id)
        .group_by(Message.status)
        .all()
    )
    total = sum(counts.values())
    return {
        "campaign_id": campaign_id,
        "campaign_status": campaign.status,
        "total": total,
        "queued": counts.get("Queued", 0),
        "sent": counts.get("Sent", 0),
        "delivered": counts.get("Delivered", 0),
        "failed": counts.get("Failed", 0),
        "messages": messaging.get_progress(db, campaign)["channels"],
    }


@router.get("/messages/delivery/summary")
def delivery_summary(
    campaign_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(delivery_roles),
):
    query = db.query(Message.status, func.count(Message.id))
    if campaign_id is not None:
        query = query.filter(Message.campaign_id == campaign_id)
    counts = dict(query.group_by(Message.status).all())
    return {
        "total": sum(counts.values()),
        "queued": counts.get("Queued", 0),
        "sent": counts.get("Sent", 0),
        "delivered": counts.get("Delivered", 0),
        "failed": counts.get("Failed", 0),
    }


@router.get("/campaigns/{campaign_id}/delivery/messages")
def campaign_delivery_messages(
    campaign_id: int,
    status_filter: str | None = Query(
        default=None,
        alias="status",
        pattern="^(Queued|Sent|Delivered|Failed)$",
    ),
    search: str | None = Query(default=None, max_length=150),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(delivery_roles),
):
    if db.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    query = db.query(Message).filter(Message.campaign_id == campaign_id)
    if status_filter:
        query = query.filter(Message.status == status_filter)
    if search:
        query = query.filter(Message.recipient.ilike(f"%{search.strip()}%"))
    total = query.count()
    rows = (
        query.order_by(Message.created_at.desc(), Message.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "messages": [
            {
                "id": item.id,
                "recipient": item.recipient,
                "channel": item.channel,
                "language": item.language,
                "status": item.status,
                "attempts": item.attempts,
                "provider_message_id": item.provider_message_id,
                "error_message": item.error_message,
                "created_at": item.created_at,
            }
            for item in rows
        ],
    }


@router.get("/messages/failed")
def failed_messages(
    campaign_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(delivery_roles),
):
    query = db.query(Message).filter(Message.status == "Failed")
    if campaign_id is not None:
        query = query.filter(Message.campaign_id == campaign_id)

    total = query.count()
    rows = (
        query.order_by(Message.created_at.desc(), Message.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "messages": [
            {
                "id": message.id,
                "campaign_id": message.campaign_id,
                "campaign_title": message.campaign.title if message.campaign else None,
                "recipient": message.recipient,
                "channel": message.channel,
                "language": message.language,
                "attempts": message.attempts,
                "provider_message_id": message.provider_message_id,
                "error_message": message.error_message,
                "created_at": message.created_at,
            }
            for message in rows
        ],
    }


@router.post("/messages/{message_id}/retry", status_code=202)
def retry_message(
    message_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(delivery_roles),
):
    message = db.get(Message, message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="Message not found.")
    if message.status != "Failed":
        raise HTTPException(status_code=409, detail="Only failed messages can be retried.")
    if message.attempts >= MAX_ATTEMPTS:
        raise HTTPException(
            status_code=409,
            detail=f"Message reached the maximum of {MAX_ATTEMPTS} attempts.",
        )
    if (
        message.audience_member_id is not None
        and (
            message.audience_member is None
            or message.audience_member.consent_status is not True
        )
    ):
        raise HTTPException(status_code=409, detail="Recipient consent is not active.")

    campaign = db.get(Campaign, message.campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    message.status = "Queued"
    message.error_message = None
    message.next_attempt_at = None
    campaign.status = "Running"
    db.commit()
    background_tasks.add_task(messaging.dispatch_campaign, campaign.id)
    return {"message_id": message.id, "status": message.status}


@router.post("/campaigns/{campaign_id}/retry-failed", status_code=202)
def retry_failed_messages(
    campaign_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(delivery_roles),
):
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    retryable = (
        db.query(Message)
        .filter(
            Message.campaign_id == campaign_id,
            Message.status == "Failed",
            Message.attempts < MAX_ATTEMPTS,
        )
        .join(Message.audience_member, isouter=True)
        .filter(
            (Message.audience_member_id.is_(None))
            | (Message.audience_member.has(consent_status=True))
        )
        .all()
    )
    if not retryable:
        raise HTTPException(status_code=409, detail="No failed messages are eligible for retry.")

    for message in retryable:
        message.status = "Queued"
        message.error_message = None
        message.next_attempt_at = None
    campaign.status = "Running"
    db.commit()
    background_tasks.add_task(messaging.dispatch_campaign, campaign.id)
    return {"campaign_id": campaign_id, "queued": len(retryable), "status": "Running"}
