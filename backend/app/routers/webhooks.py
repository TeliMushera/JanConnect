import base64
import hashlib
import hmac
import json
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.channel_setting import ChannelSetting
from app.core.config import settings
from app.models.campaign import Campaign
from app.models.engagement_event import EngagementEvent
from app.models.feedback import Feedback
from app.models.message import Message
from app.routers.engagement import _sentiment
from app.services.channels.registry import CHANNEL_CLASSES, canonical_channel
from app.services.messaging import _fallback_after_failure
from app.services.channel_secrets import decrypt_config

router = APIRouter(prefix="/webhooks", tags=["Provider webhooks"])


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _twilio_signature(url: str, values: dict[str, list[str]], auth_token: str) -> str:
    data = url + "".join(
        key + "".join(sorted(items)) for key, items in sorted(values.items())
    )
    digest = hmac.new(auth_token.encode(), data.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


def _verify_sendgrid_signature(config: dict, request: Request, raw_body: bytes) -> None:
    signature = request.headers.get("X-Twilio-Email-Event-Webhook-Signature", "")
    timestamp = request.headers.get("X-Twilio-Email-Event-Webhook-Timestamp", "")
    public_key = str(config.get("sendgrid_webhook_public_key") or "").strip()
    if not public_key:
        raise HTTPException(
            status_code=503,
            detail="Configure the SendGrid Event Webhook verification key.",
        )
    if not signature or not timestamp:
        raise HTTPException(status_code=401, detail="Missing SendGrid webhook signature.")
    try:
        key = serialization.load_pem_public_key(public_key.encode())
        key.verify(
            base64.b64decode(signature, validate=True),
            timestamp.encode() + raw_body,
            ec.ECDSA(hashes.SHA256()),
        )
    except (InvalidSignature, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid SendGrid webhook signature.")


def _normalized_delivery_status(status_value: str | None) -> str | None:
    status = str(status_value or "").strip().lower().replace("-", "_").replace(" ", "_")
    if status in {
        "sent", "queued", "accepted", "sending", "submitted", "processed",
        "deferred", "pending",
    }:
        return "Sent"
    if status in {
        "delivered", "delivered_to_handset", "read", "delivrd", "success",
    }:
        return "Delivered"
    if status in {
        "failed", "undelivered", "undeliv", "expired", "rejected", "rejectd",
        "bounce", "bounced", "dropped", "blocked",
    }:
        return "Failed"
    return None


def _find_webhook_message(
    db: Session,
    channel: str,
    provider_id: str | None,
    local_message_id: str | int | None = None,
) -> Message | None:
    if local_message_id is not None:
        try:
            message_id = int(local_message_id)
        except (TypeError, ValueError):
            message_id = None
        if message_id is not None:
            message = db.get(Message, message_id)
            if message is not None and message.channel == channel:
                return message
    if not provider_id:
        return None
    return (
        db.query(Message)
        .filter(
            Message.channel == channel,
            Message.provider_message_id == str(provider_id)[:150],
        )
        .first()
    )


def _apply_delivery_status(
    message: Message,
    normalized_status: str | None,
    failure_reason: str | None,
) -> bool:
    if normalized_status is None or message.status == "Delivered":
        return False
    if normalized_status == "Sent":
        if message.status != "Failed":
            message.status = "Sent"
        return False
    if normalized_status == "Delivered":
        message.status = "Delivered"
        message.delivered_at = message.delivered_at or _utcnow_naive()
        message.error_message = None
        message.next_attempt_at = None
        return False

    if message.status == "Failed":
        return False
    message.status = "Failed"
    message.error_message = str(
        failure_reason or "Provider reported delivery failure."
    )[:1000]
    message.next_attempt_at = (
        _utcnow_naive() + timedelta(seconds=settings.MESSAGE_RETRY_GAP_SECONDS)
        if message.attempts < 3
        else None
    )
    return message.channel in {"Email", "SMS", "WhatsApp", "Push"}


def _verify_twilio_signature(
    request: Request,
    values: dict[str, list[str]],
    auth_token: str,
    canonical_url: str,
) -> bool:
    signature = request.headers.get("X-Twilio-Signature", "")
    if not signature or not auth_token:
        return False
    return any(
        hmac.compare_digest(signature, _twilio_signature(url, values, auth_token))
        for url in dict.fromkeys((str(request.url), canonical_url))
    )


@router.post("/{channel}", include_in_schema=True)
async def provider_webhook(
    channel: str,
    request: Request,
    db: Session = Depends(get_db),
):
    name = canonical_channel(channel)
    if name is None:
        raise HTTPException(status_code=404, detail="Unknown channel.")

    setting = (
        db.query(ChannelSetting)
        .filter(ChannelSetting.channel == name)
        .first()
    )
    if setting is None or setting.mode != "live":
        raise HTTPException(status_code=404, detail="Live channel webhook is not enabled.")

    raw_body = await request.body()
    values = parse_qs(raw_body.decode("utf-8", "replace"), keep_blank_values=True)
    try:
        config = decrypt_config(
            setting.config or {},
            CHANNEL_CLASSES[name].secret_fields(),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if name == "Email":
        if str(config.get("provider") or "smtp").lower() != "sendgrid":
            raise HTTPException(
                status_code=404,
                detail="Delivery webhooks are supported for SendGrid email.",
            )
        _verify_sendgrid_signature(config, request, raw_body)
        try:
            events = json.loads(raw_body)
        except (ValueError, UnicodeDecodeError) as exc:
            raise HTTPException(status_code=400, detail="Invalid SendGrid event payload.") from exc
        if not isinstance(events, list):
            raise HTTPException(status_code=400, detail="Expected a SendGrid event list.")
        fallback_ids = set()
        for event in events:
            if not isinstance(event, dict):
                continue
            custom_args = event.get("custom_args")
            if not isinstance(custom_args, dict):
                custom_args = {}
            provider_id = event.get("sg_message_id") or event.get("provider_message_id")
            message = _find_webhook_message(
                db,
                name,
                provider_id,
                custom_args.get("janconnect_message_id")
                or event.get("janconnect_message_id"),
            )
            if message is not None:
                if message.provider_message_id is None and provider_id:
                    message.provider_message_id = str(provider_id)[:150]
                if _apply_delivery_status(
                    message,
                    _normalized_delivery_status(event.get("event")),
                    event.get("reason") or event.get("response"),
                ):
                    fallback_ids.add(message.id)
        db.commit()
        for message_id in fallback_ids:
            message = db.get(Message, message_id)
            campaign = db.get(Campaign, message.campaign_id) if message is not None else None
            if message is not None and campaign is not None:
                _fallback_after_failure(db, campaign, message)
        return Response(status_code=204)

    if name == "WhatsApp" or (
        name == "SMS" and config.get("provider", "twilio") == "twilio"
    ):
        canonical_url = str(
            config.get("status_callback_url")
            or f"{settings.PUBLIC_BASE_URL.rstrip('/')}/webhooks/{name}"
        )
        if not _verify_twilio_signature(
            request,
            values,
            str(config.get("auth_token") or ""),
            canonical_url,
        ):
            raise HTTPException(status_code=401, detail="Invalid provider signature.")
        provider_id = (values.get("MessageSid") or values.get("SmsSid") or [None])[0]
        status_value = (values.get("MessageStatus") or values.get("SmsStatus") or [None])[0]
        failure_reason = (values.get("ErrorMessage") or [None])[0]
        reply_text = (values.get("Body") or [None])[0]
    else:
        token = str(config.get("webhook_token") or "")
        supplied = request.headers.get("X-Webhook-Token", "")
        if not supplied:
            authorization = request.headers.get("Authorization", "")
            if authorization.lower().startswith("bearer "):
                supplied = authorization[7:].strip()
        if not token or not hmac.compare_digest(token, supplied):
            raise HTTPException(status_code=401, detail="Invalid webhook token.")
        if "application/json" in request.headers.get("content-type", "").lower():
            try:
                data = json.loads(raw_body)
            except ValueError as exc:
                raise HTTPException(
                    status_code=400, detail="Expected a JSON webhook payload."
                ) from exc
        else:
            data = {
                key: items[-1]
                for key, items in parse_qs(
                    raw_body.decode("utf-8", "replace"),
                    keep_blank_values=True,
                ).items()
            }
        if not isinstance(data, dict):
            raise HTTPException(status_code=400, detail="Invalid provider webhook payload.")
        provider_id = (
            data.get("provider_message_id")
            or data.get("request_id")
            or data.get("message_id")
            or data.get("messageId")
            or data.get("MessageId")
            or data.get("MessageSid")
        )
        status_value = (
            data.get("status")
            or data.get("delivery_status")
            or data.get("dlr_status")
            or data.get("deliveryStatus")
            or data.get("sms_status")
            or data.get("message_status")
            or data.get("event")
        )
        failure_reason = (
            data.get("failure_reason")
            or data.get("reason")
            or data.get("error")
        )
        reply_text = data.get("reply") or data.get("Body")

    message = _find_webhook_message(db, name, provider_id)

    reply_channel = name in {"SMS", "WhatsApp"}
    if message is None and reply_text and reply_channel:
        from_number = (values.get("From") or [""])[0]
        digits = re.sub(r"\D", "", from_number)[-10:]
        if digits:
            message = (
                db.query(Message)
                .filter(
                    Message.channel == name,
                    Message.recipient.endswith(digits),
                    Message.status.in_(("Sent", "Delivered")),
                )
                .order_by(Message.created_at.desc())
                .first()
            )
    if message is None and not (reply_text and reply_channel):
        raise HTTPException(status_code=404, detail="Message not found.")

    should_fallback = False
    if message is not None:
        should_fallback = _apply_delivery_status(
            message,
            _normalized_delivery_status(status_value),
            failure_reason or status_value,
        )

    if reply_text:
        if message is None:
            raise HTTPException(status_code=404, detail="Reply is not associated with a message.")
        if message.audience_member is not None:
            normalized_reply = re.sub(
                r"[^a-z0-9]+", " ", reply_text.casefold()
            ).strip()
            opt_out_terms = {"stop", "stopall", "unsubscribe", "cancel", "end", "quit"}
            if normalized_reply in opt_out_terms or normalized_reply.startswith(
                ("stop ", "unsubscribe ")
            ):
                message.audience_member.consent_status = False
        sentiment, score = _sentiment(reply_text, None)
        db.add(
            EngagementEvent(
                message_id=message.id,
                campaign_id=message.campaign_id,
                event_type="reply",
                language=message.language,
                device="provider webhook",
            )
        )
        db.add(
            Feedback(
                message_id=message.id,
                comments=reply_text[:4000],
                sentiment=sentiment,
                sentiment_score=score,
            )
        )

    db.commit()
    if should_fallback and message is not None:
        campaign = db.get(Campaign, message.campaign_id)
        if campaign is not None:
            _fallback_after_failure(db, campaign, message)
    return Response(status_code=204)
