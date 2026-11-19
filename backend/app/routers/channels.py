from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.channel_setting import ChannelSetting
from app.models.user import User
from app.routers.auth import require_role
from app.schemas.channel import ChannelTest, ChannelUpdate
from app.services.channel_secrets import encrypt_config
from app.services.channels.registry import (
    CHANNEL_CLASSES,
    build_channel,
    canonical_channel,
)

router = APIRouter(prefix="/channels", tags=["Channel settings"])

MASK = "********"
admin_only = require_role("Admin")


def _channel_or_404(name: str) -> str:
    canonical = canonical_channel(name)
    if canonical is None:
        raise HTTPException(status_code=404, detail="Unknown channel.")
    return canonical


def _get_setting(db: Session, channel: str) -> ChannelSetting | None:
    return db.query(ChannelSetting).filter(ChannelSetting.channel == channel).first()


def _serialize(channel: str, setting: ChannelSetting | None) -> dict:
    channel_class = CHANNEL_CLASSES[channel]
    secrets = channel_class.secret_fields()
    config = dict(setting.config or {}) if setting else {}
    return {
        "channel": channel,
        "enabled": bool(setting.enabled) if setting else False,
        "mode": setting.mode if setting else "mock",
        # Secrets are never sent back to the browser.
        "config": {k: (MASK if k in secrets and v else v) for k, v in config.items()},
        "fields": channel_class.config_fields,
        "updated_at": setting.updated_at if setting else None,
    }


@router.get("")
def list_channels(
    db: Session = Depends(get_db),
    user: User = Depends(admin_only),
):
    return [_serialize(name, _get_setting(db, name)) for name in CHANNEL_CLASSES]


@router.put("/{channel}")
def update_channel(
    channel: str,
    payload: ChannelUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(admin_only),
):
    name = _channel_or_404(channel)
    channel_class = CHANNEL_CLASSES[name]
    secrets = channel_class.secret_fields()
    allowed = {field["name"] for field in channel_class.config_fields}

    setting = _get_setting(db, name)
    current = dict(setting.config or {}) if setting else {}
    for key, value in payload.config.items():
        if key not in allowed:
            continue
        if key in secrets and value in (None, "", MASK):
            continue  # keep the stored secret
        current[key] = value.strip() if isinstance(value, str) else value

    if payload.enabled and payload.mode == "live":
        missing = channel_class(config=current, mock=False).missing_config()
        if missing:
            raise HTTPException(
                status_code=422,
                detail="Fill in before going live: " + ", ".join(missing),
            )

    try:
        current = encrypt_config(current, secrets)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if setting is None:
        setting = ChannelSetting(channel=name)
        db.add(setting)
    setting.enabled = payload.enabled
    setting.mode = payload.mode
    setting.config = current
    setting.updated_by = user.id
    db.commit()
    db.refresh(setting)
    return _serialize(name, setting)


@router.post("/{channel}/test")
def send_test_message(
    channel: str,
    payload: ChannelTest,
    db: Session = Depends(get_db),
    user: User = Depends(admin_only),
):
    name = _channel_or_404(channel)
    recipient = payload.recipient.strip()
    if name == "Email" and "@" not in recipient:
        raise HTTPException(status_code=422, detail="Enter a valid email address.")

    try:
        instance = build_channel(name, _get_setting(db, name))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    result = instance.send(
        payload.message or "This is a test message from JanConnect.",
        recipient,
        subject="JanConnect test message",
    )
    return {
        "success": result.success,
        "mode": "mock" if instance.mock else "live",
        "provider_message_id": result.provider_message_id,
        "error": result.error,
    }