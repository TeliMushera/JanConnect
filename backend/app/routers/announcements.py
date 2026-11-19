import hashlib
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.ai_content import CampaignContent
from app.models.announcement import Announcement
from app.models.audience_member import AudienceMember
from app.models.channel_setting import ChannelSetting
from app.models.campaign import Campaign
from app.models.message import Message
from app.models.push_device import PushDevice
from app.models.user import User
from app.routers.auth import require_role
from app.services.broadcast import broadcast_hub
from app.services.channel_secrets import decrypt_config, encrypt_config
from app.services.channels.registry import build_channel

router = APIRouter(tags=["Public announcements"])
logger = logging.getLogger(__name__)


class PushDeviceRegistration(BaseModel):
    token: str = Field(min_length=20, max_length=4096)
    platform: str = Field(default="web", pattern="^(web|android|ios)$")
    tracking_id: str | None = Field(default=None, min_length=8, max_length=36)


class PushDeviceRemoval(BaseModel):
    token: str = Field(min_length=20, max_length=4096)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class AnnouncementPublish(BaseModel):
    campaign_content_id: int
    title: str | None = Field(default=None, max_length=200)
    message: str | None = Field(default=None, max_length=10000)
    is_emergency: bool = False

class AnnouncementUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=10000)
    is_emergency: bool = False

@router.get("/announcements")
def list_announcements(
    language: str | None = Query(default=None, max_length=50),
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Announcement)
    if language and language.casefold() != "all":
        query = query.filter(Announcement.language.ilike(language.strip()))
    announcements = (
        query.order_by(Announcement.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": item.id,
            "campaign_id": item.campaign_id,
            "language": item.language,
            "title": item.title,
            "content": item.content,
            "is_emergency": item.is_emergency,
            "created_at": item.created_at,
        }
        for item in announcements
    ]

@router.put("/announcements/{announcement_id}")
def update_announcement(
    announcement_id: int,
    payload: AnnouncementUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin")),
):
    announcement = db.get(Announcement, announcement_id)

    if announcement is None:
        raise HTTPException(status_code=404, detail="Announcement not found.")

    title = payload.title.strip()
    message = payload.message.strip()

    if not title or not message:
        raise HTTPException(
            status_code=422,
            detail="Title and message cannot be empty.",
        )

    announcement.title = title
    announcement.content = message
    announcement.is_emergency = payload.is_emergency

    db.commit()
    db.refresh(announcement)

    return {
        "id": announcement.id,
        "title": announcement.title,
        "content": announcement.content,
        "is_emergency": announcement.is_emergency,
    }

@router.delete("/announcements/{announcement_id}")
def delete_announcement(
    announcement_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin")),
):
    announcement = db.get(Announcement, announcement_id)

    if announcement is None:
        raise HTTPException(status_code=404, detail="Announcement not found.")

    db.delete(announcement)
    db.commit()

    return {"message": "Announcement deleted successfully."}

@router.post("/announcements/publish", status_code=201)
def publish_announcement(
    payload: AnnouncementPublish,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin", "Campaign Manager")),
):
    content = db.get(CampaignContent, payload.campaign_content_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Campaign content not found.")
    if content.status != "Approved":
        raise HTTPException(status_code=409, detail="Only approved content can be broadcast.")

    setting = (
        db.query(ChannelSetting)
        .filter(ChannelSetting.channel == "Web Broadcast")
        .first()
    )
    if setting is None or not setting.enabled:
        raise HTTPException(status_code=409, detail="Enable Web Broadcast in Channel Settings first.")

    campaign = db.get(Campaign, content.campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    announcement = Announcement(
        campaign_id=campaign.id,
        campaign_content_id=content.id,
        created_by=user.id,
        language=content.language,
        title=payload.title.strip() if payload.title and payload.title.strip() else campaign.title,
        content=payload.message.strip() if payload.message and payload.message.strip() else content.text,
        is_emergency=payload.is_emergency or campaign.campaign_type == "Emergency Alert",
    )
    db.add(announcement)
    db.commit()
    db.refresh(announcement)

    channel = build_channel("Web Broadcast", setting)
    result = channel.send(
        announcement.content,
        "all",
        subject=announcement.title,
        language=announcement.language,
        is_emergency=announcement.is_emergency,
    )
    if not result.success:
        raise HTTPException(status_code=502, detail=result.error or "Broadcast failed.")

    push_summary = {"enabled": False, "sent": 0, "failed": 0}
    push_setting = (
        db.query(ChannelSetting)
        .filter(ChannelSetting.channel == "Push", ChannelSetting.enabled.is_(True))
        .first()
    )
    if push_setting is not None:
        push_summary["enabled"] = True
        push_channel = build_channel("Push", push_setting)
        devices = db.query(PushDevice).filter(PushDevice.enabled.is_(True)).all()
        for device in devices:
            token = decrypt_config(
                {"token": device.encrypted_token}, {"token"}
            )["token"]
            push_result = push_channel.send(
                announcement.content, token, subject=announcement.title
            )
            push_summary["sent" if push_result.success else "failed"] += 1
            if not push_result.success:
                logger.warning(
                    "Push notification for announcement %s failed: %s",
                    announcement.id,
                    push_result.error,
                )
    return {
        "id": announcement.id,
        "provider_message_id": result.provider_message_id,
        "push": push_summary,
    }


@router.post("/public/push/devices", status_code=201)
def register_push_device(
    payload: PushDeviceRegistration,
    db: Session = Depends(get_db),
):
    member_id = None
    if payload.tracking_id:
        message = (
            db.query(Message)
            .filter(Message.tracking_id == payload.tracking_id)
            .first()
        )
        if message is None or message.audience_member_id is None:
            raise HTTPException(status_code=404, detail="Recipient reference not found.")
        member = db.get(AudienceMember, message.audience_member_id)
        if member is None or member.consent_status is not True:
            raise HTTPException(status_code=409, detail="Active recipient consent is required.")
        member_id = member.id

    token_hash = _token_hash(payload.token)
    device = (
        db.query(PushDevice)
        .filter(PushDevice.token_hash == token_hash)
        .first()
    )
    try:
        encrypted = encrypt_config({"token": payload.token}, {"token"})["token"]
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if device is None:
        device = PushDevice(token_hash=token_hash, encrypted_token=encrypted)
        db.add(device)
    device.encrypted_token = encrypted
    device.audience_member_id = member_id
    device.platform = payload.platform
    device.enabled = True
    db.commit()
    return {"registered": True, "linked_to_recipient": member_id is not None}


@router.delete("/public/push/devices", status_code=204)
def unregister_push_device(
    payload: PushDeviceRemoval,
    db: Session = Depends(get_db),
):
    token_hash = _token_hash(payload.token)
    device = db.query(PushDevice).filter(PushDevice.token_hash == token_hash).first()
    if device is not None:
        device.enabled = False
        db.commit()


@router.websocket("/announcements/stream")
async def announcement_stream(websocket: WebSocket, language: str = "English"):
    await websocket.accept()
    queue, subscriber = broadcast_hub.subscribe(language)
    try:
        while True:
            await websocket.send_json(await queue.get())
    except WebSocketDisconnect:
        pass
    finally:
        broadcast_hub.unsubscribe(subscriber)
