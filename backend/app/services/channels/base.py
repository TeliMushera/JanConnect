from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import uuid4


@dataclass
class SendResult:
    success: bool
    provider_message_id: str | None = None
    error: str | None = None


class BaseChannel(ABC):
    """Common interface for every delivery channel.

    To add a new channel (WhatsApp, Push, ...), subclass this, set `name`,
    `recipient_field` and `config_fields`, implement `_send_live`, and
    register the class in `registry.CHANNEL_CLASSES`.
    """

    name: str = ""
    # Attribute of AudienceMember that holds this channel's address.
    recipient_field: str = ""
    # Describes the settings form (the frontend renders it automatically).
    config_fields: list[dict] = []

    def __init__(self, config: dict | None = None, mock: bool = True):
        self.config = config or {}
        self.mock = mock

    @classmethod
    def secret_fields(cls) -> set[str]:
        return {f["name"] for f in cls.config_fields if f.get("secret")}

    def missing_config(self) -> list[str]:
        """Labels of required settings that are still empty (live mode)."""
        return [
            f["label"]
            for f in self.config_fields
            if f.get("required") and not str(self.config.get(f["name"]) or "").strip()
        ]

    def send(self, message: str, recipient: str, **options) -> SendResult:
        """Send one message. Never raises; failures come back in SendResult."""
        if not recipient or not recipient.strip():
            return SendResult(False, error="Recipient address is missing.")
        if self.mock:
            return self._send_mock(recipient)
        missing = self.missing_config()
        if missing:
            return SendResult(False, error="Missing settings: " + ", ".join(missing))
        try:
            return self._send_live(message, recipient.strip(), **options)
        except Exception as exc:  # provider/network problems must not crash a send
            error = str(exc)
            for field in self.secret_fields():
                secret = str(self.config.get(field) or "")
                if secret:
                    error = error.replace(secret, "[redacted]")
            return SendResult(False, error=error[:300])

    def _send_mock(self, recipient: str) -> SendResult:
        # Demo helper: addresses containing "fail" (or phones ending 0000) fail.
        lowered = recipient.lower().strip()
        if "fail" in lowered or lowered.endswith("0000"):
            return SendResult(False, error="Mock provider: simulated delivery failure.")
        return SendResult(
            True, provider_message_id=f"mock-{self.name.lower()}-{uuid4().hex[:12]}"
        )

    @abstractmethod
    def _send_live(self, message: str, recipient: str, **options) -> SendResult:
        """Talk to the real provider. May raise; send() handles errors."""