import base64
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.core.config import settings
from app.services.channels.base import BaseChannel, SendResult

PROVIDER_REQUIRED = {
    "twilio": ("account_sid", "auth_token", "from_number"),
    "fast2sms": ("api_key",),
}


def normalize_phone(raw: str, country_code: str = "91") -> str:
    """Return the number in E.164 form (+919876543210)."""
    raw = (raw or "").strip()
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("+"):
        return "+" + digits
    if len(digits) == 10:
        return f"+{country_code}{digits}"
    if len(digits) == 11 and digits.startswith("0"):
        return f"+{country_code}{digits[1:]}"
    return "+" + digits


def _post(url: str, body: bytes, headers: dict) -> dict:
    request = Request(url, data=body, headers=headers, method="POST")
    try:
        with urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8") or "{}")
    except HTTPError as exc:
        try:
            error_data = json.loads(exc.read().decode("utf-8"))
            error_message = error_data.get("message", "Unknown provider error")
            error_code = error_data.get("code", "N/A")
        except (json.JSONDecodeError, UnicodeDecodeError):
            error_message = "Unable to read provider error"
            error_code = "N/A"

        raise RuntimeError(
            f"Provider returned HTTP {exc.code}. "
            f"Error code: {error_code}. "
            f"Message: {error_message}"
        ) from exc
    except URLError as exc:
        raise RuntimeError(
            "Could not reach the messaging provider."
        ) from exc


class SMSChannel(BaseChannel):
    name = "SMS"
    recipient_field = "phone"
    config_fields = [
        {"name": "provider", "label": "Provider", "type": "select",
         "required": True, "default": "twilio",
         "options": [{"value": "twilio", "label": "Twilio"},
                     {"value": "fast2sms", "label": "Fast2SMS"}]},
        {"name": "account_sid", "label": "Twilio Account SID", "type": "text",
         "show_when": {"provider": "twilio"}},
        {"name": "auth_token", "label": "Twilio Auth Token", "type": "password",
         "secret": True, "show_when": {"provider": "twilio"}},
        {"name": "from_number", "label": "Twilio sender number", "type": "text",
         "placeholder": "+15551234567", "show_when": {"provider": "twilio"}},
        {"name": "api_key", "label": "Fast2SMS API key", "type": "password",
         "secret": True, "show_when": {"provider": "fast2sms"}},
        {"name": "default_country_code", "label": "Default country code",
         "type": "text", "default": "91", "placeholder": "91"},
        {"name": "status_callback_url", "label": "Delivery callback URL",
         "type": "text", "placeholder": "https://your-domain/webhooks/SMS",
         "show_when": {"provider": "twilio"}},
        {"name": "webhook_token", "label": "Webhook token (non-Twilio providers)",
         "type": "password", "secret": True,
         "show_when": {"provider": "fast2sms"}},
    ]

    def _provider(self) -> str:
        return str(self.config.get("provider") or "twilio").strip().lower()

    def missing_config(self) -> list[str]:
        labels = {f["name"]: f["label"] for f in self.config_fields}
        required = PROVIDER_REQUIRED.get(self._provider())
        if required is None:
            return ["SMS provider"]
        return [
            labels[name]
            for name in required
            if not str(self.config.get(name) or "").strip()
        ]

    def _send_live(self, message: str, recipient: str, **_options) -> SendResult:
        _ = _options
        provider = self._provider()
        country_code = str(self.config.get("default_country_code") or "91").lstrip("+")
        number = normalize_phone(recipient, country_code)
        if provider == "twilio":
            return self._send_twilio(message, number)
        if provider == "fast2sms":
            return self._send_fast2sms(message, number)
        return SendResult(False, error=f"Unsupported SMS provider: {provider}")

    def _send_twilio(self, message: str, number: str) -> SendResult:
        sid = str(self.config["account_sid"]).strip()
        token = str(self.config["auth_token"]).strip()
        callback = str(
            self.config.get("status_callback_url")
            or f"{settings.PUBLIC_BASE_URL.rstrip('/')}/webhooks/SMS"
        ).strip()
        body = urlencode(
            {
                "To": number,
                "From": str(self.config["from_number"]).strip(),
                "Body": message,
                "StatusCallback": callback,
            }
        ).encode()
        auth = base64.b64encode(f"{sid}:{token}".encode()).decode()
        data = _post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            body,
            {"Authorization": f"Basic {auth}",
             "Content-Type": "application/x-www-form-urlencoded"},
        )
        if data.get("sid"):
            return SendResult(True, provider_message_id=data["sid"])
        return SendResult(False, error="Twilio rejected the message.")

    def _send_fast2sms(self, message: str, number: str) -> SendResult:
        payload = {
            "route": "q",
            "message": message,
            "language": "english" if message.isascii() else "unicode",
            "flash": 0,
            "numbers": number[-10:],
        }
        data = _post(
            "https://www.fast2sms.com/dev/bulkV2",
            json.dumps(payload).encode(),
            {"authorization": str(self.config["api_key"]).strip(),
             "Content-Type": "application/json"},
        )
        request_id = data.get("request_id")
        if data.get("return") is True and request_id:
            return SendResult(True, provider_message_id=str(request_id)[:150])
        return SendResult(False, error="Fast2SMS rejected the message.")