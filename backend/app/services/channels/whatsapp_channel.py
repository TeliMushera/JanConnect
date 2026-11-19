import json

from app.services.channels.base import BaseChannel, SendResult
from app.services.channels.sms_channel import _post, normalize_phone


class WhatsAppChannel(BaseChannel):
    """Twilio WhatsApp delivery using an approved Content template."""

    name = "WhatsApp"
    recipient_field = "phone"
    config_fields = [
        {"name": "account_sid", "label": "Twilio Account SID", "type": "text", "required": True},
        {"name": "auth_token", "label": "Twilio Auth Token", "type": "password", "required": True, "secret": True},
        {"name": "from_number", "label": "WhatsApp sender (whatsapp:+...)", "type": "text", "required": True},
        {"name": "template_sid", "label": "Approved template SID", "type": "text", "required": True},
        {"name": "content_variables", "label": "Template variables JSON", "type": "text"},
        {"name": "status_callback_url", "label": "Delivery callback URL", "type": "text"},
    ]

    def _send_live(self, message: str, recipient: str, **options) -> SendResult:
        sid = str(self.config["account_sid"]).strip()
        token = str(self.config["auth_token"]).strip()
        sender = str(self.config["from_number"]).strip()
        if not sender.startswith("whatsapp:"):
            sender = "whatsapp:" + sender

        body = {
            "To": "whatsapp:" + normalize_phone(recipient),
            "From": sender,
            "ContentSid": str(self.config["template_sid"]).strip(),
        }
        callback = str(self.config.get("status_callback_url") or "").strip()
        if callback:
            body["StatusCallback"] = callback
        raw_variables = self.config.get("content_variables")
        if raw_variables:
            try:
                variables = json.loads(raw_variables)
            except (TypeError, json.JSONDecodeError) as exc:
                raise ValueError("Template variables must be valid JSON.") from exc
            body["ContentVariables"] = json.dumps(
                {
                    key: str(value).replace("{{message}}", message)
                    for key, value in variables.items()
                }
            )

        import base64
        from urllib.parse import urlencode

        authorization = base64.b64encode(f"{sid}:{token}".encode()).decode()
        response = _post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            urlencode(body).encode(),
            {
                "Authorization": f"Basic {authorization}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        if response.get("sid"):
            return SendResult(True, provider_message_id=response["sid"])
        return SendResult(
            False,
            error=str(response.get("message") or "WhatsApp provider rejected the message.")[:300],
        )
