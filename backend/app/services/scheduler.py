import asyncio
import logging
from datetime import datetime

from fastapi import HTTPException

from app.database import SessionLocal
from app.models.campaign import Campaign
from app.models.message import Message
from app.services import messaging
from app.services.automation import queue_due_followups

logger = logging.getLogger(__name__)


def run_scheduler_once(session_factory=SessionLocal) -> None:
    db = session_factory()
    try:
        due_campaign_ids = [
            campaign_id
            for (campaign_id,) in db.query(Campaign.id)
            .filter(
                Campaign.status == "Scheduled",
                Campaign.start_date <= datetime.utcnow(),
            )
            .order_by(Campaign.start_date)
            .all()
        ]
    finally:
        db.close()

    for campaign_id in due_campaign_ids:
        campaign_db = session_factory()
        try:
            campaign = campaign_db.get(Campaign, campaign_id)
            if campaign is None or campaign.status != "Scheduled":
                continue
            messaging.prepare_send(campaign_db, campaign)
        except HTTPException as exc:
            campaign_db.rollback()
            campaign = campaign_db.get(Campaign, campaign_id)
            if campaign is not None:
                campaign.status = "Failed"
                campaign_db.commit()
            logger.error("Scheduled campaign %s could not be queued: %s", campaign_id, exc.detail)
            continue
        except Exception:
            campaign_db.rollback()
            logger.exception("Could not queue scheduled campaign %s", campaign_id)
            continue
        finally:
            campaign_db.close()
        messaging.dispatch_campaign(campaign_id, session_factory=session_factory)

    retry_db = session_factory()
    try:
        due_retries = (
            retry_db.query(Message)
            .filter(
                Message.status == "Failed",
                Message.attempts < 3,
                Message.next_attempt_at.isnot(None),
                Message.next_attempt_at <= datetime.utcnow(),
            )
            .all()
        )
        campaign_ids = set()
        for message in due_retries:
            campaign = retry_db.get(Campaign, message.campaign_id)
            if campaign is None or campaign.status == "Cancelled":
                continue
            message.status = "Queued"
            message.next_attempt_at = None
            campaign_ids.add(message.campaign_id)
            if campaign.status not in {"Cancelled"}:
                campaign.status = "Running"
        retry_db.commit()
    except Exception:
        retry_db.rollback()
        logger.exception("Could not queue automatically retryable messages")
        return
    finally:
        retry_db.close()

    for campaign_id in campaign_ids:
        messaging.dispatch_campaign(campaign_id, session_factory=session_factory)

    for campaign_id in queue_due_followups(session_factory=session_factory):
        messaging.dispatch_campaign(campaign_id, session_factory=session_factory)


async def scheduler_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(run_scheduler_once)
        except Exception:
            logger.exception("Campaign scheduler iteration failed")
        await asyncio.sleep(15)
