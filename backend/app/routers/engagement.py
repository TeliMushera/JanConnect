from collections import Counter
from datetime import datetime, timedelta, timezone
import re
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.config import settings
from app.models.audience_member import AudienceMember
from app.models.campaign import Campaign
from app.models.channel_setting import ChannelSetting
from app.models.engagement_event import EngagementEvent
from app.models.feedback import Feedback
from app.models.message import Message
from app.models.tracked_link import TrackedLink
from app.models.user import User
from app.routers.auth import require_role
from app.services.channels.registry import build_channel
from app.services.messaging import _send_message

router = APIRouter(tags=["Engagement and feedback"])
analytics_roles = require_role("Admin", "Campaign Manager", "Communication Team")
URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
POSITIVE_WORDS = {
    "good", "great", "helpful", "clear", "excellent", "thanks", "thank", "love",
    "useful", "easy", "ಸಹಾಯ", "ಚೆನ್ನಾಗಿದೆ",
}
NEGATIVE_WORDS = {
    "bad", "poor", "unclear", "wrong", "confusing", "problem", "issue", "hate",
    "difficult", "ನಿರಾಶೆ",
}


class FeedbackRequest(BaseModel):
    tracking_id: str = Field(min_length=8, max_length=36)
    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def require_feedback(self):
        if self.rating is None and not (self.comment and self.comment.strip()):
            raise ValueError("Provide a rating or comment.")
        return self


class FeedbackReplyRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


def _sentiment(comment: str | None, rating: int | None) -> tuple[str, float]:
    words = set(re.findall(r"\w+", (comment or "").lower()))
    polarity = len(words & POSITIVE_WORDS) - len(words & NEGATIVE_WORDS)
    if polarity == 0 and rating is not None:
        polarity = rating - 3
    score = max(-1.0, min(1.0, polarity / 3))
    label = "positive" if score > 0.15 else "negative" if score < -0.15 else "neutral"
    return label, score


def _message_for_tracking(db: Session, tracking_id: str) -> Message:
    message = db.query(Message).filter(Message.tracking_id == tracking_id).first()
    if message is None:
        raise HTTPException(status_code=404, detail="Tracking link not found.")
    return message


def _record_event(
    db: Session,
    message: Message,
    event_type: str,
    request: Request,
    target_url: str | None = None,
) -> None:
    device = request.headers.get("user-agent", "")[:120] or None
    db.add(
        EngagementEvent(
            message_id=message.id,
            campaign_id=message.campaign_id,
            event_type=event_type,
            language=message.language,
            device=device,
            target_url=target_url,
        )
    )


@router.get("/track/{tracking_id}/open.png", include_in_schema=False)
def track_open(
    tracking_id: str,
    request: Request,
    db: Session = Depends(get_db),
):
    message = _message_for_tracking(db, tracking_id)
    _record_event(db, message, "open", request)
    db.commit()
    return Response(
        content=bytes.fromhex(
            "47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b"
        ),
        media_type="image/gif",
        headers={"Cache-Control": "no-store, max-age=0"},
    )


@router.get("/track/{tracking_id}/click", include_in_schema=False)
def track_click(
    tracking_id: str,
    request: Request,
    url: str = Query(min_length=8, max_length=2048),
    db: Session = Depends(get_db),
):
    message = _message_for_tracking(db, tracking_id)
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(status_code=422, detail="Only absolute HTTP(S) links can be tracked.")
    embedded_urls = {
        candidate.rstrip(".,;:!?)")
        for candidate in URL_PATTERN.findall(message.content or "")
    }
    if url not in embedded_urls:
        raise HTTPException(status_code=403, detail="The link is not part of this message.")
    _record_event(db, message, "click", request, target_url=url)
    db.commit()
    return RedirectResponse(url=url, status_code=307)


@router.get("/t/{code}", include_in_schema=False)
def redirect_tracked_link(
    code: str,
    request: Request,
    db: Session = Depends(get_db),
):
    tracked_link = db.query(TrackedLink).filter(TrackedLink.code == code).first()
    if tracked_link is None:
        raise HTTPException(status_code=404, detail="Tracked link not found.")
    parsed = urlsplit(tracked_link.target_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(status_code=410, detail="Tracked destination is no longer available.")
    _record_event(db, tracked_link.message, "click", request, tracked_link.target_url)
    db.commit()
    return RedirectResponse(url=tracked_link.target_url, status_code=307)


@router.post("/public/feedback", status_code=201)
def submit_feedback(
    payload: FeedbackRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    message = _message_for_tracking(db, payload.tracking_id)
    sentiment, score = _sentiment(payload.comment, payload.rating)
    feedback = Feedback(
        message_id=message.id,
        rating=payload.rating,
        comments=payload.comment.strip() if payload.comment else None,
        sentiment=sentiment,
        sentiment_score=score,
    )
    db.add(feedback)
    _record_event(db, message, "participate", request)
    if payload.comment and payload.comment.strip():
        _record_event(db, message, "reply", request)
    db.commit()
    db.refresh(feedback)
    return {
        "id": feedback.id,
        "sentiment": feedback.sentiment,
        "message": "Thank you for your feedback.",
    }


@router.get("/feedback")
def list_feedback(
    sentiment: str | None = Query(
        default=None, pattern="^(positive|neutral|negative)$"
    ),
    language: str | None = Query(default=None, max_length=50),
    campaign_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(analytics_roles),
):
    query = db.query(Feedback).join(Message, Feedback.message_id == Message.id)
    if sentiment:
        query = query.filter(Feedback.sentiment == sentiment)
    if language:
        query = query.filter(Message.language.ilike(language.strip()))
    if campaign_id is not None:
        query = query.filter(Message.campaign_id == campaign_id)
    total = query.count()
    rows = (
        query.order_by(Feedback.created_at.desc(), Feedback.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    comments = [
        row[0]
        for row in query.with_entities(Feedback.comments)
        .filter(Feedback.comments.is_not(None))
        .limit(500)
        .all()
        if row[0]
    ]
    stop_words = {
        "this", "that", "with", "from", "have", "what", "when", "where", "your",
        "they", "there", "about", "would", "could", "please", "very", "more",
        "some", "them", "were", "been", "will", "just", "into", "also", "and",
        "the", "for", "you", "are", "was", "but", "not", "our", "can", "how",
        "has", "had", "its", "too", "all", "any", "who", "why",
    }
    words = [
        word
        for comment in comments
        for word in re.findall(r"[a-zA-Z]{4,}", comment.lower())
        if word not in stop_words
    ]
    return {
        "items": [
            {
                "id": item.id,
                "campaign_id": item.message.campaign_id,
                "message_id": item.message.id,
                "recipient": item.message.recipient,
                "language": item.message.language,
                "channel": item.message.channel,
                "rating": item.rating,
                "comment": item.comments,
                "sentiment": item.sentiment,
                "sentiment_score": item.sentiment_score,
                "is_resolved": item.is_resolved,
                "created_at": item.created_at,
            }
            for item in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "keywords": [
            {"word": word, "count": count}
            for word, count in Counter(words).most_common(10)
        ],
        "common_questions": [
            comment for comment in comments if "?" in comment
        ][:5],
    }


@router.patch("/feedback/{feedback_id}/resolve")
def resolve_feedback(
    feedback_id: int,
    resolved: bool = True,
    db: Session = Depends(get_db),
    user: User = Depends(analytics_roles),
):
    feedback = db.get(Feedback, feedback_id)
    if feedback is None:
        raise HTTPException(status_code=404, detail="Feedback not found.")
    feedback.is_resolved = resolved
    db.commit()
    return {"id": feedback.id, "is_resolved": feedback.is_resolved}


@router.post("/feedback/{feedback_id}/reply", status_code=201)
def reply_to_feedback(
    feedback_id: int,
    payload: FeedbackReplyRequest,
    db: Session = Depends(get_db),
    user: User = Depends(analytics_roles),
):
    feedback = db.get(Feedback, feedback_id)
    if feedback is None:
        raise HTTPException(status_code=404, detail="Feedback not found.")
    original = feedback.message
    member = db.get(AudienceMember, original.audience_member_id)
    if member is None or member.consent_status is not True:
        raise HTTPException(
            status_code=409,
            detail="The recipient has no active consent; a reply cannot be sent.",
        )
    setting = (
        db.query(ChannelSetting)
        .filter(
            ChannelSetting.channel == original.channel,
            ChannelSetting.enabled.is_(True),
        )
        .first()
    )
    if setting is None:
        raise HTTPException(status_code=409, detail="The original channel is disabled.")
    if not original.recipient:
        raise HTTPException(
            status_code=409, detail="The original message has no recipient address."
        )
    campaign = db.get(Campaign, original.campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    outbound = Message(
        campaign_id=campaign.id,
        audience_member_id=member.id,
        channel=original.channel,
        recipient=original.recipient,
        language=original.language,
        content=payload.message.strip(),
        status="Queued",
        tracking_id=str(uuid4()),
    )
    db.add(outbound)
    db.flush()
    try:
        channel = build_channel(original.channel, setting)
    except (RuntimeError, ValueError) as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    result = _send_message(db, channel, outbound, campaign)
    outbound.attempts = 1
    if result.success:
        outbound.status = "Sent"
        outbound.provider_message_id = result.provider_message_id
        outbound.sent_at = datetime.now(timezone.utc).replace(tzinfo=None)
    else:
        outbound.status = "Failed"
        outbound.error_message = result.error
        outbound.next_attempt_at = (
            datetime.now(timezone.utc).replace(tzinfo=None)
            + timedelta(seconds=settings.MESSAGE_RETRY_GAP_SECONDS)
            if outbound.attempts < 3
            else None
        )
    db.commit()
    return {
        "id": outbound.id,
        "status": outbound.status,
        "provider_message_id": outbound.provider_message_id,
        "error": outbound.error_message,
    }


@router.get("/campaigns/{campaign_id}/engagement")
def campaign_engagement(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(analytics_roles),
):
    if db.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    total_sent = (
        db.query(func.count(Message.id))
        .filter(
            Message.campaign_id == campaign_id,
            Message.status.in_(("Sent", "Delivered")),
        )
        .scalar()
        or 0
    )
    event_types = ("open", "click", "reply", "participate")
    metrics = {}
    for event_type in event_types:
        metrics[event_type] = (
            db.query(func.count(func.distinct(EngagementEvent.message_id)))
            .filter(
                EngagementEvent.campaign_id == campaign_id,
                EngagementEvent.event_type == event_type,
            )
            .scalar()
            or 0
        )
    metrics["responded"] = (
        db.query(func.count(func.distinct(EngagementEvent.message_id)))
        .filter(
            EngagementEvent.campaign_id == campaign_id,
            EngagementEvent.event_type.in_(("reply", "participate")),
        )
        .scalar()
        or 0
    )

    feedback_rows = (
        db.query(Feedback.sentiment, func.count(Feedback.id))
        .join(Message, Feedback.message_id == Message.id)
        .filter(Message.campaign_id == campaign_id)
        .group_by(Feedback.sentiment)
        .all()
    )
    sentiment = {label: count for label, count in feedback_rows}
    by_channel = (
        db.query(Message.channel, EngagementEvent.event_type, func.count(func.distinct(Message.id)))
        .join(EngagementEvent, EngagementEvent.message_id == Message.id)
        .filter(Message.campaign_id == campaign_id)
        .group_by(Message.channel, EngagementEvent.event_type)
        .all()
    )
    by_language = (
        db.query(Message.language, EngagementEvent.event_type, func.count(func.distinct(Message.id)))
        .join(EngagementEvent, EngagementEvent.message_id == Message.id)
        .filter(Message.campaign_id == campaign_id)
        .group_by(Message.language, EngagementEvent.event_type)
        .all()
    )

    def group_metrics(rows):
        grouped = {}
        for key, event_type, count in rows:
            grouped.setdefault(key, {})[event_type] = count
        return grouped

    return {
        "campaign_id": campaign_id,
        "sent": total_sent,
        "open_rate": round(metrics["open"] * 100 / total_sent, 2) if total_sent else 0,
        "click_rate": round(metrics["click"] * 100 / total_sent, 2) if total_sent else 0,
        "response_rate": round(metrics["responded"] * 100 / total_sent, 2) if total_sent else 0,
        "participation_rate": round(metrics["participate"] * 100 / total_sent, 2) if total_sent else 0,
        "events": metrics,
        "sentiment": sentiment,
        "by_channel": group_metrics(by_channel),
        "by_language": group_metrics(by_language),
    }
