"""Campaign sending: plan the audience, queue messages, deliver them."""

import logging
import re
import time
from dataclasses import dataclass
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from datetime import timezone
from urllib.parse import urlencode
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import SessionLocal
from app.models.ai_content import CampaignContent, GeneratedContent
from app.models.audience_member import AudienceMember
from app.models.campaign import Campaign
from app.models.channel_setting import ChannelSetting
from app.models.message import Message
from app.models.push_device import PushDevice
from app.models.tracked_link import TrackedLink
from app.models.segment import Segment
from app.services.channels.base import SendResult
from app.services.channels.registry import build_channel
from app.services.channel_secrets import decrypt_config
from app.services.message_rules import (
    contact_for,
    personalize,
    pick_content,
    route_for_member,
    supported_campaign_channels,
)
from app.services.segment_rule_engine import build_segment_query

logger = logging.getLogger(__name__)
URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)


def _tracked_message_content(
    db: Session,
    message: Message,
    content: str | None = None,
) -> str:
    tracking_id = message.tracking_id
    if not tracking_id:
        return content if content is not None else message.content
    content = content if content is not None else message.content
    base_url = settings.PUBLIC_BASE_URL.rstrip("/")
    links: dict[str, str] = {}
    created = False

    for match in URL_PATTERN.finditer(content):
        destination = match.group(0).rstrip(".,;:!?)")
        if destination not in links:
            tracked_link = (
                db.query(TrackedLink)
                .filter(
                    TrackedLink.message_id == message.id,
                    TrackedLink.target_url == destination,
                )
                .first()
            )
            if tracked_link is None:
                tracked_link = TrackedLink(
                    message_id=message.id,
                    code=uuid4().hex[:12],
                    target_url=destination,
                )
                db.add(tracked_link)
                db.flush()
                created = True
            links[destination] = f"{base_url}/t/{tracked_link.code}"
    if created:
        db.commit()

    def replace(match):
        destination = match.group(0).rstrip(".,;:!?)")
        suffix = match.group(0)[len(destination):]
        return links[destination] + suffix

    return URL_PATTERN.sub(replace, content)


def _send_message(db: Session, channel, message: Message, campaign: Campaign):
    if message.channel.lower() == "push":
        devices = (
            db.query(PushDevice)
            .filter(
                PushDevice.audience_member_id == message.audience_member_id,
                PushDevice.enabled.is_(True),
            )
            .order_by(PushDevice.updated_at.desc())
            .all()
        )
        if not devices:
            return SendResult(False, error="No registered push device is available.")
        results = []
        for device in devices:
            token = decrypt_config(
                {"token": device.encrypted_token}, {"token"}
            )["token"]
            results.append(
                channel.send(
                    message.content,
                    token,
                    subject=campaign.title,
                    link=f"{settings.PUBLIC_FRONTEND_URL.rstrip('/')}/announcements",
                )
            )
        successful = next((result for result in results if result.success), None)
        if successful:
            return successful
        return SendResult(
            False,
            error="; ".join(result.error or "Push delivery failed." for result in results),
        )

    send_content = message.content
    if message.channel.lower() in {"email", "sms", "whatsapp"}:
        feedback_query = urlencode(
            {"tracking_id": message.tracking_id, "language": message.language}
        )
        feedback_url = (
            f"{settings.PUBLIC_FRONTEND_URL.rstrip('/')}/feedback?{feedback_query}"
        )
        send_content = f"{send_content}\n\nShare feedback: {feedback_url}"
        send_content = _tracked_message_content(db, message, send_content)
    options = {"subject": campaign.title}
    if message.channel.lower() == "email" and message.tracking_id:
        options["open_tracking_url"] = (
            f"{settings.PUBLIC_BASE_URL.rstrip('/')}/track/"
            f"{message.tracking_id}/open.png"
        )
    if message.channel.lower() == "email":
        options["janconnect_message_id"] = message.id
    return channel.send(send_content, message.recipient or "", **options)


def _next_recurrence(campaign: Campaign, now: datetime | None = None) -> datetime:
    current_time = now or datetime.now(timezone.utc).replace(tzinfo=None)
    zone = ZoneInfo(campaign.schedule_timezone or "UTC")
    current_run = campaign.start_date or current_time
    local_run = current_run.replace(tzinfo=timezone.utc).astimezone(zone)
    interval = timedelta(days=1 if campaign.recurrence == "daily" else 7)
    next_local = local_run + interval
    next_utc = next_local.astimezone(timezone.utc).replace(tzinfo=None)
    while next_utc <= current_time:
        next_local += interval
        next_utc = next_local.astimezone(timezone.utc).replace(tzinfo=None)
    return next_utc


@dataclass(frozen=True)
class _ApprovedContentFallback:
    generated_content_id: int
    language: str
    segment: str
    channel: str
    text: str
    id: int | None = None


def _approved_contents(db: Session, campaign: Campaign):
    contents = (
        db.query(CampaignContent)
        .filter(
            CampaignContent.campaign_id == campaign.id,
            CampaignContent.status == "Approved",
        )
        .order_by(CampaignContent.id.desc())
        .all()
    )
    represented_generated_ids = {
        item.generated_content_id
        for item in contents
        if item.generated_content_id is not None
        and item.language.lower() == "english"
        and item.segment.lower() == "all"
    }
    represented_titles = {
        (
            item.channel.lower(),
            " ".join(item.topic.split()).casefold(),
        )
        for item in db.query(GeneratedContent)
        .filter(GeneratedContent.id.in_(represented_generated_ids))
        .all()
    } if represented_generated_ids else set()

    generated = (
        db.query(GeneratedContent)
        .filter(
            GeneratedContent.campaign_id == campaign.id,
            GeneratedContent.status == "Approved",
            GeneratedContent.is_archived.is_(False),
        )
        .order_by(GeneratedContent.id.desc())
        .all()
    )
    seen_titles = set(represented_titles)
    for item in generated:
        if item.id in represented_generated_ids:
            continue
        title_key = (
            item.channel.lower(),
            " ".join(item.topic.split()).casefold(),
        )
        if title_key in seen_titles:
            continue
        seen_titles.add(title_key)
        contents.append(
            _ApprovedContentFallback(
                generated_content_id=item.id,
                language="English",
                segment="All",
                channel=item.channel,
                text=item.output,
            )
        )
    return contents


def _ensure_campaign_content(
    db: Session,
    campaign: Campaign,
    content: CampaignContent | _ApprovedContentFallback,
    materialized_ids: dict[int, int],
) -> int | None:
    if content.id is not None:
        return content.id

    generated_content_id = getattr(content, "generated_content_id", None)
    if generated_content_id is None:
        return None
    if generated_content_id in materialized_ids:
        return materialized_ids[generated_content_id]

    generated = db.get(GeneratedContent, generated_content_id)
    if (
        generated is None
        or generated.campaign_id != campaign.id
        or generated.status != "Approved"
        or generated.is_archived
    ):
        raise HTTPException(
            status_code=409,
            detail="Approved campaign content changed. Refresh the launch preview.",
        )

    campaign_content = CampaignContent(
        campaign_id=campaign.id,
        generated_content_id=generated.id,
        created_by=generated.created_by,
        language=content.language,
        segment=content.segment,
        channel=content.channel,
        text=content.text,
        status="Approved",
    )
    db.add(campaign_content)
    db.flush()
    materialized_ids[generated.id] = campaign_content.id
    return campaign_content.id


def _fallback_after_failure(db: Session, campaign: Campaign, message: Message) -> bool:
    member = db.get(AudienceMember, message.audience_member_id)
    if member is None or member.consent_status is not True:
        return False

    campaign_order = supported_campaign_channels(campaign.channels)
    if message.channel not in campaign_order:
        return False
    failed_index = campaign_order.index(message.channel)
    fallback_order = campaign_order[failed_index + 1 :] + campaign_order[:failed_index]
    if not fallback_order:
        return False

    approved_content = _approved_contents(db, campaign)
    materialized_content_ids: dict[int, int] = {}
    attempted_fallbacks = []
    for fallback_name in fallback_order:
        if fallback_name == "Push":
            has_device = (
                db.query(PushDevice.id)
                .filter(
                    PushDevice.audience_member_id == member.id,
                    PushDevice.enabled.is_(True),
                )
                .first()
                is not None
            )
            recipient = f"push-member:{member.id}" if has_device else None
        else:
            recipient = contact_for(member, fallback_name)
        content = pick_content(
            approved_content,
            message.language,
            fallback_name,
            ["All"],
        )
        if recipient is None or content is None:
            continue
        setting = (
            db.query(ChannelSetting)
            .filter(ChannelSetting.channel == fallback_name)
            .first()
        )
        if setting is None or not setting.enabled:
            continue

        prior_attempt = (
            db.query(Message)
            .filter(
                Message.campaign_id == campaign.id,
                Message.audience_member_id == member.id,
                Message.channel == fallback_name,
            )
            .order_by(Message.id.desc())
            .first()
        )
        if prior_attempt is not None:
            if prior_attempt.status in {"Queued", "Sent", "Delivered"}:
                message.next_attempt_at = None
                message.error_message = (
                    f"{message.channel} failed; fallback through {fallback_name} "
                    f"is already {prior_attempt.status.lower()}."
                )
                db.commit()
                return True
            continue

        campaign_content_id = _ensure_campaign_content(
            db, campaign, content, materialized_content_ids
        )
        fallback = Message(
            campaign_id=campaign.id,
            audience_member_id=member.id,
            campaign_content_id=campaign_content_id,
            channel=fallback_name,
            recipient=recipient,
            language=content.language,
            content=personalize(content.text, member),
            status="Queued",
            tracking_id=str(uuid4()),
        )
        db.add(fallback)
        db.flush()
        message.next_attempt_at = None
        if attempted_fallbacks:
            attempted_fallbacks[-1].next_attempt_at = None

        channel = build_channel(fallback_name, setting)
        result = _send_message(db, channel, fallback, campaign)
        fallback.attempts = 1
        if result.success:
            fallback.status = "Sent"
            fallback.sent_at = datetime.utcnow()
            fallback.provider_message_id = result.provider_message_id
            fallback.error_message = None
        else:
            fallback.status = "Failed"
            fallback.error_message = result.error
            fallback.next_attempt_at = (
                datetime.utcnow() + timedelta(seconds=settings.MESSAGE_RETRY_GAP_SECONDS)
                if fallback.attempts < 3
                else None
            )
        db.commit()
        attempted_fallbacks.append(fallback)
        if channel.mock and settings.MOCK_SEND_DELAY_SECONDS:
            time.sleep(settings.MOCK_SEND_DELAY_SECONDS)
        if result.success:
            for prior_attempt in attempted_fallbacks:
                prior_attempt.next_attempt_at = None
            message.error_message = (
                f"WhatsApp failed; delivered through {fallback_name}."
            )
            db.commit()
            return True
    return False

LAUNCHABLE_STATUSES = {"Approved", "Scheduled"}
ACTIVE_MESSAGE_STATUSES = ("Queued", "Sent", "Delivered")
SKIP_LABELS = {
    "no_consent": "No consent / opted out",
    "no_contact": "No email or phone for the campaign channels",
    "no_content": "No approved content for their language",
}


# ---------------------------------------------------------------- planning


def channel_status(db: Session, channel: str) -> dict:
    """Is this channel switched on and fully configured?"""
    setting = db.query(ChannelSetting).filter(ChannelSetting.channel == channel).first()
    instance = build_channel(channel, setting)
    enabled = bool(setting.enabled) if setting else False
    missing = [] if instance.mock else instance.missing_config()
    return {
        "channel": channel,
        "enabled": enabled,
        "mode": "mock" if instance.mock else "live",
        "missing": missing,
        "ready": enabled and not missing,
    }


def _resolve_audience(db: Session, campaign: Campaign):
    segment_ids = list(campaign.target_segments or [])
    if not segment_ids:
        raise HTTPException(
            status_code=400,
            detail="This campaign has no target segments. Edit the campaign and pick an audience.",
        )
    segments = db.query(Segment).filter(Segment.id.in_(segment_ids)).all()
    found_segment_ids = {segment.id for segment in segments}
    missing_segment_ids = set(segment_ids) - found_segment_ids
    if missing_segment_ids:
        raise HTTPException(
            status_code=409,
            detail=(
                "Selected audience segment(s) no longer exist: "
                f"{sorted(missing_segment_ids)}."
            ),
        )
    members = {}
    segment_names = defaultdict(list)
    for segment in segments:
        try:
            query = build_segment_query(db, segment.filter_rules or {})
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Segment '{segment.name}' has invalid rules: {exc}",
            ) from exc
        for member in query.all():
            members[member.id] = member
            segment_names[member.id].append(segment.name)
    return members, segment_names


def build_plan(db: Session, campaign: Campaign) -> dict:
    channels = supported_campaign_channels(campaign.channels)
    if not channels:
        raise HTTPException(
            status_code=400,
            detail="Select at least one supported delivery channel for this campaign.",
        )

    members, segment_names = _resolve_audience(db, campaign)
    contents = _approved_contents(db, campaign)
    items = []
    skipped: Counter = Counter()
    push_member_ids = {
        member_id
        for (member_id,) in db.query(PushDevice.audience_member_id)
        .filter(
            PushDevice.enabled.is_(True),
            PushDevice.audience_member_id.isnot(None),
        )
        .all()
    }
    for member in sorted(members.values(), key=lambda m: m.id):
        if member.consent_status is not True:
            skipped["no_consent"] += 1
            continue
        route = route_for_member(
            member, channels, push_available=member.id in push_member_ids
        )
        if route is None:
            skipped["no_contact"] += 1
            continue
        channel, address = route
        content = pick_content(
            contents, member.preferred_language, channel, segment_names[member.id]
        )
        if content is None:
            skipped["no_content"] += 1
            continue
        items.append(
            {"member": member, "channel": channel, "address": address, "content": content}
        )

    return {
        "channels": channels,
        "contents": contents,
        "items": items,
        "skipped": dict(skipped),
        "audience_total": len(members),
    }


def build_preview(db: Session, campaign: Campaign) -> dict:
    """Everything the Launch screen shows before the user clicks Send now."""
    blockers: list[str] = []
    if campaign.status in {"Running"}:
        blockers.append("This campaign is already sending.")
    elif campaign.status not in LAUNCHABLE_STATUSES:
        blockers.append(
            f"Campaign status is '{campaign.status}'. Set it to Approved "
            "(Campaign Management) before sending."
        )

    preview = {
        "campaign": {
            "id": campaign.id,
            "title": campaign.title,
            "status": campaign.status,
            "channels": campaign.channels or [],
        },
        "audience_total": 0,
        "eligible": 0,
        "skipped": [],
        "by_channel": [],
        "by_language": {},
        "content": [],
    }

    try:
        plan = build_plan(db, campaign)
    except HTTPException as exc:
        blockers.append(str(exc.detail))
        preview.update(blockers=blockers, can_send=False)
        return preview

    if not plan["contents"]:
        blockers.append(
            "This campaign has no approved content. Approve content in Content Studio first."
        )
    if not plan["items"]:
        blockers.append(
            "No eligible recipients (check consent, contacts and approved languages)."
        )

    by_channel = Counter(item["channel"] for item in plan["items"])
    preview["audience_total"] = plan["audience_total"]
    preview["eligible"] = len(plan["items"])
    preview["skipped"] = [
        {"reason": SKIP_LABELS[key], "count": count}
        for key, count in plan["skipped"].items()
    ]
    preview["by_language"] = dict(
        Counter(item["content"].language for item in plan["items"])
    )
    preview["content"] = [
        {
            "id": c.id,
            "generated_content_id": getattr(c, "generated_content_id", None),
            "language": c.language,
            "segment": c.segment,
            "channel": c.channel,
            "text": c.text,
            "preview": c.text[:140],
        }
        for c in plan["contents"]
    ]
    for channel in plan["channels"]:
        status = channel_status(db, channel)
        status["count"] = by_channel.get(channel, 0)
        preview["by_channel"].append(status)
        if status["count"] and not status["ready"]:
            reason = (
                "is switched off"
                if not status["enabled"]
                else "is missing: " + ", ".join(status["missing"])
            )
            blockers.append(f"{channel} {reason}. Fix it in Channel Settings.")

    preview.update(blockers=blockers, can_send=not blockers)
    return preview


# ----------------------------------------------------------------- sending


def prepare_send(db: Session, campaign: Campaign) -> dict:
    """Create one Queued Message per recipient and mark the campaign Running."""
    preview = build_preview(db, campaign)
    if not preview["can_send"]:
        raise HTTPException(status_code=409, detail=" ".join(preview["blockers"]))

    plan = build_plan(db, campaign)
    already = {
        (member_id, channel)
        for member_id, channel in db.query(Message.audience_member_id, Message.channel)
        .filter(
            Message.campaign_id == campaign.id,
            Message.status.in_(ACTIVE_MESSAGE_STATUSES),
        )
        .filter(
            Message.created_at >= campaign.start_date
            if campaign.recurrence and campaign.start_date
            else True
        )
        .all()
    }

    queued = 0
    materialized_content_ids: dict[int, int] = {}
    for item in plan["items"]:
        member, channel, content = item["member"], item["channel"], item["content"]
        if (member.id, channel) in already:
            continue  # never message the same person twice on one channel
        campaign_content_id = _ensure_campaign_content(
            db, campaign, content, materialized_content_ids
        )
        db.add(
            Message(
                campaign_id=campaign.id,
                audience_member_id=member.id,
                campaign_content_id=campaign_content_id,
                channel=channel,
                recipient=item["address"],
                language=content.language,
                content=personalize(content.text, member),
                status="Queued",
                tracking_id=str(uuid4()),
            )
        )
        queued += 1

    if queued == 0:
        raise HTTPException(
            status_code=409,
            detail="Every eligible recipient has already received this campaign.",
        )

    campaign.status = "Running"
    db.commit()
    return {
        "campaign_id": campaign.id,
        "queued": queued,
        "skipped": preview["skipped"],
        "status": "Running",
    }


def dispatch_campaign(campaign_id: int, session_factory=SessionLocal) -> None:
    """Deliver every Queued message of a campaign (runs in the background)."""
    db = session_factory()
    try:
        campaign = db.get(Campaign, campaign_id)
        if campaign is None:
            return
        if campaign.status == "Cancelled":
            return

        channels: dict = {}
        queued_ids = [
            row[0]
            for row in db.query(Message.id)
            .filter(Message.campaign_id == campaign_id, Message.status == "Queued")
            .order_by(Message.id)
            .all()
        ]

        for message_id in queued_ids:
            message = db.get(Message, message_id)
            if message is None or message.status != "Queued":
                continue
            if (
                message.audience_member_id is not None
                and (
                    message.audience_member is None
                    or message.audience_member.consent_status is not True
                )
            ):
                message.status = "Failed"
                message.error_message = "Consent was withdrawn before delivery; message was not sent."
                message.next_attempt_at = None
                db.commit()
                continue

            channel = channels.get(message.channel)
            if channel is None:
                setting = (
                    db.query(ChannelSetting)
                    .filter(ChannelSetting.channel == message.channel)
                    .first()
                )
                if setting is None or not setting.enabled:
                    message.status = "Failed"
                    message.error_message = "Channel was disabled before delivery; message was not sent."
                    message.next_attempt_at = None
                    db.commit()
                    continue
                channel = channels[message.channel] = build_channel(message.channel, setting)

            result = _send_message(db, channel, message, campaign)
            message.attempts = (message.attempts or 0) + 1
            if result.success:
                message.status = "Sent"
                message.sent_at = datetime.utcnow()
                message.provider_message_id = result.provider_message_id
                message.error_message = None
                message.next_attempt_at = None
            else:
                message.status = "Failed"
                message.error_message = result.error
                message.next_attempt_at = (
                    datetime.utcnow() + timedelta(seconds=settings.MESSAGE_RETRY_GAP_SECONDS)
                    if message.attempts < 3
                    else None
                )
            db.commit()
            if not result.success:
                _fallback_after_failure(db, campaign, message)

            if channel.mock and settings.MOCK_SEND_DELAY_SECONDS:
                time.sleep(settings.MOCK_SEND_DELAY_SECONDS)

        delivered_any = (
            db.query(func.count(Message.id))
            .filter(
                Message.campaign_id == campaign_id,
                Message.status.in_(("Sent", "Delivered")),
            )
            .scalar()
        )
        if campaign.recurrence:
            campaign.start_date = _next_recurrence(campaign)
            campaign.status = "Scheduled"
        else:
            campaign.status = "Completed" if delivered_any else "Failed"
        db.commit()
    except Exception:
        logger.exception("Sending campaign %s crashed", campaign_id)
        db.rollback()
        campaign = db.get(Campaign, campaign_id)
        if campaign is not None:
            campaign.status = "Failed"
            db.commit()
    finally:
        db.close()


def get_progress(db: Session, campaign: Campaign) -> dict:
    rows = (
        db.query(Message.channel, Message.status, func.count(Message.id))
        .filter(Message.campaign_id == campaign.id)
        .group_by(Message.channel, Message.status)
        .all()
    )
    totals: Counter = Counter()
    per_channel: dict = defaultdict(Counter)
    for channel, status, count in rows:
        totals[status] += count
        per_channel[channel][status] += count

    total = sum(totals.values())
    processed = totals["Sent"] + totals["Delivered"] + totals["Failed"]
    return {
        "campaign_id": campaign.id,
        "campaign_status": campaign.status,
        "total": total,
        "queued": totals["Queued"],
        "sent": totals["Sent"],
        "delivered": totals["Delivered"],
        "failed": totals["Failed"],
        "processed": processed,
        "percent": round(processed * 100 / total) if total else 0,
        "finished": bool(
            total and totals["Queued"] == 0 and campaign.status in {"Completed", "Failed"}
        ),
        "channels": [
            {
                "channel": channel,
                "total": sum(counts.values()),
                "queued": counts["Queued"],
                "sent": counts["Sent"],
                "delivered": counts["Delivered"],
                "failed": counts["Failed"],
            }
            for channel, counts in sorted(per_channel.items())
        ],
    }