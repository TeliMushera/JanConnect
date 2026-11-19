from app.services.channels.base import BaseChannel
from app.services.channels.email_channel import EmailChannel
from app.services.channels.sms_channel import SMSChannel
from app.services.channels.whatsapp_channel import WhatsAppChannel
from app.services.channels.web_broadcast_channel import WebBroadcastChannel
from app.services.channels.push_channel import PushChannel
from app.services.channel_secrets import decrypt_config

# Add new channels here (Task 14: WhatsApp, Push, Web broadcast).
CHANNEL_CLASSES: dict[str, type[BaseChannel]] = {
    "Email": EmailChannel,
    "SMS": SMSChannel,
    "WhatsApp": WhatsAppChannel,
    "Web Broadcast": WebBroadcastChannel,
    "Push": PushChannel,
}


def canonical_channel(name: str | None) -> str | None:
    key = (name or "").strip().lower()
    for channel in CHANNEL_CLASSES:
        if channel.lower() == key:
            return channel
    return None


def build_channel(name: str, setting=None) -> BaseChannel:
    """Create a channel from its saved ChannelSetting (or mock defaults)."""
    canonical = canonical_channel(name)
    if canonical is None:
        raise ValueError(f"Unsupported channel: {name}")
    mock = True if setting is None else setting.mode != "live"
    config = dict(setting.config or {}) if setting is not None else {}
    if setting is not None and not mock:
        config = decrypt_config(
            config,
            CHANNEL_CLASSES[canonical].secret_fields(),
        )
    return CHANNEL_CLASSES[canonical](config=config, mock=mock)