import json
from urllib.error import HTTPError, URLError
from urllib.request import Request as URLRequest, urlopen

from google.auth.transport.requests import Request
from google.oauth2.service_account import Credentials

from app.services.channels.base import BaseChannel, SendResult
from app.services.channel_secrets import ENCRYPTED_PREFIX

FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"


class PushChannel(BaseChannel):
    """Firebase Cloud Messaging using its HTTP v1 service-account flow."""

    name = "Push"
    recipient_field = ""
    config_fields = [
        {
            "name": "project_id",
            "label": "Firebase project ID",
            "type": "text",
            "required": True,
        },
        {
            "name": "service_account_json",
            "label": "Firebase service account JSON",
            "type": "textarea",
            "required": True,
            "secret": True,
        },
    ]

    def missing_config(self) -> list[str]:
        missing = []
        project_id = str(self.config.get("project_id") or "").strip()
        raw_credentials = self.config.get("service_account_json")
        if not project_id:
            missing.append("Firebase project ID")
        if not raw_credentials:
            missing.append("Firebase service account JSON")
        elif isinstance(raw_credentials, str) and raw_credentials.startswith(ENCRYPTED_PREFIX):
            pass
        else:
            try:
                credentials = json.loads(raw_credentials)
            except (TypeError, json.JSONDecodeError):
                missing.append("valid Firebase service account JSON")
            else:
                if credentials.get("project_id") != project_id:
                    missing.append("service account project ID matching the Firebase project")
                if not credentials.get("client_email") or not credentials.get("private_key"):
                    missing.append("service account client email and private key")
        return missing

    def _send_live(self, message: str, recipient: str, **options) -> SendResult:
        service_account = json.loads(self.config["service_account_json"])
        credentials = Credentials.from_service_account_info(
            service_account, scopes=[FCM_SCOPE]
        )
        credentials.refresh(Request())
        payload = {
            "message": {
                "token": recipient,
                "notification": {
                    "title": str(options.get("subject") or "JanConnect"),
                    "body": message,
                },
                "webpush": {
                    "fcmOptions": {
                        "link": str(options.get("link") or "http://localhost:5173/announcements")
                    }
                },
            }
        }
        request = URLRequest(
            "https://fcm.googleapis.com/v1/projects/"
            f"{self.config['project_id']}/messages:send",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {credentials.token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8") or "{}")
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", "ignore")[:200]
            raise RuntimeError(f"Firebase returned HTTP {exc.code}: {detail}") from exc
        except URLError as exc:
            raise RuntimeError(f"Could not reach Firebase: {exc.reason}") from exc
        return SendResult(
            True,
            provider_message_id=str(result.get("name") or "")[:150] or None,
        )
