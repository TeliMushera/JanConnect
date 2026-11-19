from uuid import uuid4

from app.services.broadcast import broadcast_hub
from app.services.channels.base import BaseChannel, SendResult


class WebBroadcastChannel(BaseChannel):
    name = "Web Broadcast"
    recipient_field = ""
    config_fields = []

    def send(self, message: str, recipient: str, **options) -> SendResult:
        payload = {
            "title": options.get("subject") or "Public announcement",
            "message": message,
            "language": options.get("language") or "English",
            "is_emergency": bool(options.get("is_emergency")),
        }
        broadcast_hub.publish(payload)
        return SendResult(
            True,
            provider_message_id=f"web-{uuid4().hex[:12]}",
        )

    def _send_live(self, message: str, recipient: str, **options) -> SendResult:
        return self.send(message, recipient, **options)
