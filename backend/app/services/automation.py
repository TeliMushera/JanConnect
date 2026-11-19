import logging
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.ai_content import CampaignContent
from app.models.audience_member import AudienceMember
from app.models.audience_segment import AudienceSegment
from app.models.automation_execution import AutomationExecution
from app.models.automation_rule import AutomationRule
from app.models.campaign import Campaign
from app.models.channel_setting import ChannelSetting
from app.models.engagement_event import EngagementEvent
from app.models.message import Message
from app.models.segment import Segment
from app.services.message_rules import contact_for, personalize, pick_content

logger = logging.getLogger(__name__)


def _segment_names(db: Session, campaign: Campaign, member_id: int) -> list[str]:
    return [
        name
        for (name,) in (
            db.query(Segment.name)
            .join(AudienceSegment, AudienceSegment.segment_id == Segment.id)
            .filter(
                Segment.id.in_(campaign.target_segments or [-1]),
                AudienceSegment.audience_member_id == member_id,
            )
            .all()
        )
    ]


def queue_due_followups(
    now: datetime | None = None,
    session_factory=SessionLocal,
) -> set[int]:
    current_time = now or datetime.utcnow()
    queued_campaign_ids: set[int] = set()
    db = session_factory()
    try:
        rules = db.query(AutomationRule).filter(AutomationRule.enabled.is_(True)).all()
        for rule in rules:
            campaign = db.get(Campaign, rule.campaign_id)
            if campaign is None or campaign.status not in {
                "Approved",
                "Scheduled",
                "Running",
                "Completed",
            }:
                continue
            cutoff = current_time - timedelta(hours=rule.unopened_hours)
            has_open = (
                db.query(EngagementEvent.id)
                .filter(
                    EngagementEvent.message_id == Message.id,
                    EngagementEvent.event_type == "open",
                )
                .exists()
            )
            already_used = (
                db.query(AutomationExecution.id)
                .filter(
                    AutomationExecution.rule_id == rule.id,
                    AutomationExecution.source_message_id == Message.id,
                )
                .exists()
            )
            sources = (
                db.query(Message)
                .filter(
                    Message.campaign_id == campaign.id,
                    Message.channel == rule.source_channel,
                    Message.status.in_(("Sent", "Delivered")),
                    Message.sent_at.isnot(None),
                    Message.sent_at <= cutoff,
                    Message.audience_member_id.isnot(None),
                    Message.automated.is_(False),
                    ~has_open,
                    ~already_used,
                )
                .order_by(Message.id)
                .all()
            )
            setting = (
                db.query(ChannelSetting)
                .filter(
                    ChannelSetting.channel == rule.fallback_channel,
                    ChannelSetting.enabled.is_(True),
                )
                .first()
            )
            if setting is None:
                continue

            approved_content = (
                db.query(CampaignContent)
                .filter(
                    CampaignContent.campaign_id == campaign.id,
                    CampaignContent.status == "Approved",
                )
                .order_by(CampaignContent.id.desc())
                .all()
            )
            for source in sources:
                member = db.get(AudienceMember, source.audience_member_id)
                if member is None or member.consent_status is not True:
                    continue
                recipient = contact_for(member, rule.fallback_channel)
                if recipient is None:
                    continue
                content = pick_content(
                    approved_content,
                    source.language or member.preferred_language,
                    rule.fallback_channel,
                    _segment_names(db, campaign, member.id),
                )
                if content is None:
                    continue

                followup = Message(
                    campaign_id=campaign.id,
                    audience_member_id=member.id,
                    campaign_content_id=content.id,
                    channel=rule.fallback_channel,
                    recipient=recipient,
                    language=content.language,
                    content=personalize(content.text, member),
                    status="Queued",
                    tracking_id=str(uuid4()),
                    automated=True,
                )
                db.add(followup)
                db.flush()
                db.add(
                    AutomationExecution(
                        rule_id=rule.id,
                        source_message_id=source.id,
                        followup_message_id=followup.id,
                    )
                )
                campaign.status = "Running"
                try:
                    db.commit()
                except IntegrityError:
                    db.rollback()
                    logger.info(
                        "A follow-up for message %s was already queued by another worker.",
                        source.id,
                    )
                    continue
                queued_campaign_ids.add(campaign.id)
    except Exception:
        db.rollback()
        logger.exception("Could not queue automated campaign follow-ups")
    finally:
        db.close()
    return queued_campaign_ids
