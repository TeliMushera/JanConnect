import json
import smtplib
from html import escape
import re
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.services.channels.base import BaseChannel, SendResult


class EmailChannel(BaseChannel):
    """Email via SMTP or the SendGrid v3 Mail Send API."""

    name = "Email"
    recipient_field = "email"
    config_fields = [
        {
            "name": "provider",
            "label": "Provider",
            "type": "select",
            "required": True,
            "default": "smtp",
            "options": [
                {"value": "smtp", "label": "SMTP"},
                {"value": "sendgrid", "label": "SendGrid API"},
            ],
        },
        {
            "name": "smtp_host",
            "label": "SMTP host",
            "type": "text",
            "required": True,
            "placeholder": "smtp.gmail.com",
            "show_when": {"provider": "smtp"},
        },
        {
            "name": "smtp_port",
            "label": "SMTP port",
            "type": "number",
            "required": True,
            "placeholder": "587",
            "show_when": {"provider": "smtp"},
        },
        {
            "name": "smtp_username",
            "label": "SMTP username",
            "type": "text",
            "required": True,
            "show_when": {"provider": "smtp"},
        },
        {
            "name": "smtp_password",
            "label": "SMTP password",
            "type": "password",
            "required": True,
            "secret": True,
            "show_when": {"provider": "smtp"},
        },
        {
            "name": "sendgrid_api_key",
            "label": "SendGrid API key",
            "type": "password",
            "required": True,
            "secret": True,
            "show_when": {"provider": "sendgrid"},
        },
        {
            "name": "from_email",
            "label": "From email",
            "type": "text",
            "required": True,
            "placeholder": "alerts@yourorg.org",
        },
        {
            "name": "from_name",
            "label": "From name",
            "type": "text",
            "required": False,
            "placeholder": "JanConnect",
        },
        {
            "name": "sendgrid_webhook_public_key",
            "label": "SendGrid Event Webhook verification public key",
            "type": "textarea",
            "required": False,
            "secret": True,
            "show_when": {"provider": "sendgrid"},
        },
    ]

    def _provider(self) -> str:
        return str(self.config.get("provider") or "smtp").strip().lower()

    def missing_config(self) -> list[str]:
        provider = self._provider()
        if provider == "smtp":
            required = (
                "smtp_host",
                "smtp_port",
                "smtp_username",
                "smtp_password",
                "from_email",
            )
        elif provider == "sendgrid":
            required = (
                "sendgrid_api_key",
                "from_email",
            )
        else:
            return ["Email provider"]

        labels = {field["name"]: field["label"] for field in self.config_fields}
        missing = [
            labels[name]
            for name in required
            if not str(self.config.get(name) or "").strip()
        ]
        if provider == "smtp" and self.config.get("smtp_port"):
            try:
                port = int(self.config["smtp_port"])
            except (TypeError, ValueError):
                missing.append("Valid SMTP port")
            else:
                if not 1 <= port <= 65535:
                    missing.append("Valid SMTP port")
        return missing

    def _send_live(self, message: str, recipient: str, **options) -> SendResult:
        provider = self._provider()
        if provider == "sendgrid":
            return self._send_sendgrid(message, recipient, **options)
        if provider != "smtp":
            return SendResult(False, error=f"Unsupported email provider: {provider}")

        host = str(self.config["smtp_host"]).strip()
        port = int(self.config.get("smtp_port") or 587)
        username = str(self.config.get("smtp_username") or "").strip()
        password = str(self.config.get("smtp_password") or "")
        from_email = str(self.config["from_email"]).strip()
        from_name = str(self.config.get("from_name") or "").strip()

        email = EmailMessage()
        email["Subject"] = options.get("subject") or "Public announcement"
        email["From"] = formataddr((from_name, from_email)) if from_name else from_email
        email["To"] = recipient
        message_id = make_msgid()
        email["Message-ID"] = message_id
        self._set_body(email, message, options.get("open_tracking_url"))

        server = (
            smtplib.SMTP_SSL(host, port, timeout=15)
            if port == 465
            else smtplib.SMTP(host, port, timeout=15)
        )
        with server:
            server.ehlo()
            if port != 465:
                if not server.has_extn("starttls"):
                    raise RuntimeError("SMTP server does not offer STARTTLS.")
                server.starttls()
                server.ehlo()
            server.login(username, password)
            refused = server.send_message(email)
        if refused:
            return SendResult(False, error="SMTP server rejected the recipient.")

        return SendResult(True, provider_message_id=message_id.strip("<>"))

    def _send_sendgrid(self, message: str, recipient: str, **options) -> SendResult:
        sender = {"email": str(self.config["from_email"]).strip()}
        from_name = str(self.config.get("from_name") or "").strip()
        if from_name:
            sender["name"] = from_name
        payload = {
            "personalizations": [
                {
                    "to": [{"email": recipient}],
                    **(
                        {"custom_args": {"janconnect_message_id": str(message_id)}}
                        if (message_id := options.get("janconnect_message_id"))
                        else {}
                    ),
                }
            ],
            "from": sender,
            "subject": str(options.get("subject") or "Public announcement"),
            "content": [{"type": "text/plain", "value": message}],
        }
        html_body = self._html_body(message, options.get("open_tracking_url"))
        if html_body is not None:
            payload["content"].append({"type": "text/html", "value": html_body})

        request = Request(
            "https://api.sendgrid.com/v3/mail/send",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {self.config['sendgrid_api_key']}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=15) as response:
                if response.status != 202:
                    return SendResult(
                        False,
                        error=f"SendGrid returned unexpected HTTP status {response.status}.",
                    )
                provider_id = response.headers.get("X-Message-Id")
        except HTTPError as exc:
            raise RuntimeError(f"SendGrid returned HTTP {exc.code}.") from exc
        except URLError as exc:
            raise RuntimeError("Could not reach SendGrid.") from exc

        return SendResult(
            True,
            provider_message_id=(provider_id or "").strip()[:150] or None,
        )

    @staticmethod
    def _set_body(email: EmailMessage, message: str, tracking_url: str | None) -> None:
        email.set_content(message)
        html_body = EmailChannel._html_body(message, tracking_url)
        if html_body is not None:
            email.add_alternative(html_body, subtype="html")

    @staticmethod
    def _html_body(message: str, tracking_url: str | None) -> str | None:
        if not tracking_url:
            return None
        linked_message_parts = []
        cursor = 0
        for match in re.finditer(r"https?://[^\s<>\"']+", message, re.IGNORECASE):
            url = match.group(0)
            linked_message_parts.extend(
                (
                    escape(message[cursor:match.start()]),
                    f'<a href="{escape(url, quote=True)}">{escape(url)}</a>',
                )
            )
            cursor = match.end()
        linked_message_parts.append(escape(message[cursor:]))
        linked_message = "".join(linked_message_parts)
        return (
            f"<html><body><pre>{linked_message}</pre>"
            f'<img src="{escape(tracking_url, quote=True)}" width="1" height="1" '
            'alt="" style="display:none"></body></html>'
        )