import unittest
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs

from app.services.channels.email_channel import EmailChannel
from app.services.channels.push_channel import PushChannel
from app.services.channels.registry import build_channel, canonical_channel
from app.services.channels.sms_channel import SMSChannel, normalize_phone
from app.services.channels.whatsapp_channel import WhatsAppChannel
from app.services.message_rules import (
    personalize,
    pick_content,
    route_for_member,
    supported_campaign_channels,
)


def member(**overrides):
    values = {
        "name": "Asha",
        "id": 9,
        "city": "Mysuru",
        "state": "Karnataka",
        "email": "asha@example.com",
        "phone": "9876543210",
        "preferred_channel": "SMS",
        "preferred_language": "Kannada",
        "occupation": None,
        "organization_department": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def content(id, language="English", segment="All", channel="SMS", text="hi"):
    return SimpleNamespace(
        id=id, language=language, segment=segment, channel=channel, text=text
    )


class MockChannelTests(unittest.TestCase):
    def test_mock_send_succeeds_with_provider_id(self):
        result = EmailChannel(mock=True).send("Hello", "asha@example.com")
        self.assertTrue(result.success)
        self.assertTrue(result.provider_message_id.startswith("mock-email-"))

    def test_mock_send_can_simulate_failure(self):
        self.assertFalse(SMSChannel(mock=True).send("Hi", "9876540000").success)
        self.assertFalse(EmailChannel(mock=True).send("Hi", "fail@example.com").success)

    def test_empty_recipient_fails(self):
        self.assertFalse(EmailChannel(mock=True).send("Hi", "  ").success)

    def test_live_mode_reports_missing_settings_without_network(self):
        result = EmailChannel(config={}, mock=False).send("Hi", "a@b.com")
        self.assertFalse(result.success)
        self.assertIn("SMTP host", result.error)

    def test_smtp_live_send_uses_tls_and_returns_message_id(self):
        server = MagicMock()
        server.has_extn.return_value = True
        server.send_message.return_value = {}
        with patch(
            "app.services.channels.email_channel.smtplib.SMTP",
            return_value=server,
        ):
            result = EmailChannel(
                config={
                    "provider": "smtp",
                    "smtp_host": "smtp.example.test",
                    "smtp_port": 587,
                    "smtp_username": "sender",
                    "smtp_password": "private",
                    "from_email": "sender@example.test",
                },
                mock=False,
            ).send("Hello", "recipient@example.test")

        self.assertTrue(result.success)
        self.assertTrue(result.provider_message_id)
        server.starttls.assert_called_once()
        server.login.assert_called_once_with("sender", "private")
        server.send_message.assert_called_once()

    def test_sendgrid_live_send_returns_provider_id_without_network(self):
        response = MagicMock()
        response.status = 202
        response.headers = {"X-Message-Id": "sendgrid-message-123"}
        response.__enter__.return_value = response
        with patch(
            "app.services.channels.email_channel.urlopen",
            return_value=response,
        ) as send_request:
            result = EmailChannel(
                config={
                    "provider": "sendgrid",
                    "sendgrid_api_key": "private-api-key",
                    "from_email": "sender@example.test",
                },
                mock=False,
            ).send(
                "Hello",
                "recipient@example.test",
                subject="Test subject",
                janconnect_message_id=41,
            )

        request = send_request.call_args.args[0]
        payload = json.loads(request.data)
        self.assertTrue(result.success)
        self.assertEqual(result.provider_message_id, "sendgrid-message-123")
        self.assertEqual(
            payload["personalizations"][0]["custom_args"]["janconnect_message_id"],
            "41",
        )
        self.assertEqual(request.get_header("Authorization"), "Bearer private-api-key")

    def test_live_provider_failures_do_not_return_configured_secret(self):
        channel = EmailChannel(
            config={
                "provider": "sendgrid",
                "sendgrid_api_key": "private-api-key",
                "from_email": "sender@example.test",
            },
            mock=False,
        )
        with patch(
            "app.services.channels.email_channel.urlopen",
            side_effect=RuntimeError("provider echoed private-api-key"),
        ):
            result = channel.send("Hello", "recipient@example.test")
        self.assertFalse(result.success)
        self.assertNotIn("private-api-key", result.error)

    def test_sms_live_sends_return_provider_ids_without_network(self):
        with patch(
            "app.services.channels.sms_channel._post",
            return_value={"sid": "twilio-message-1"},
        ) as post:
            twilio_result = SMSChannel(
                config={
                    "provider": "twilio",
                    "account_sid": "AC123",
                    "auth_token": "private-token",
                    "from_number": "+15551234567",
                    "status_callback_url": "https://app.example.test/webhooks/SMS",
                },
                mock=False,
            ).send("Hello", "9876543210")
        self.assertEqual(twilio_result.provider_message_id, "twilio-message-1")
        self.assertIn("StatusCallback", post.call_args.args[1].decode())

        with patch(
            "app.services.channels.sms_channel._post",
            return_value={"return": True, "request_id": "fast2sms-request-1"},
        ):
            fast2sms_result = SMSChannel(
                config={
                    "provider": "fast2sms",
                    "api_key": "private-api-key",
                },
                mock=False,
            ).send("Hello", "9876543210")
        self.assertEqual(
            fast2sms_result.provider_message_id, "fast2sms-request-1"
        )

    def test_sms_required_settings_depend_on_provider(self):
        twilio = SMSChannel(config={"provider": "twilio"}, mock=False)
        self.assertEqual(len(twilio.missing_config()), 3)
        fast = SMSChannel(config={"provider": "fast2sms", "api_key": "k"}, mock=False)
        self.assertEqual(fast.missing_config(), [])

    def test_secret_fields_are_declared(self):
        self.assertEqual(
            EmailChannel.secret_fields(),
            {
                "smtp_password",
                "sendgrid_api_key",
                "sendgrid_webhook_public_key",
            },
        )
        self.assertEqual(
            SMSChannel.secret_fields(),
            {"auth_token", "api_key", "webhook_token"},
        )

    def test_registry(self):
        self.assertEqual(canonical_channel("email"), "Email")
        self.assertEqual(canonical_channel("whatsapp"), "WhatsApp")
        self.assertEqual(canonical_channel("push"), "Push")
        self.assertIsNone(canonical_channel("Carrier pigeon"))
        self.assertTrue(build_channel("sms").mock)
        self.assertTrue(build_channel("push").mock)
        live = build_channel("SMS", SimpleNamespace(config={"provider": "twilio"}, mode="live"))
        self.assertFalse(live.mock)

    def test_push_channel_mock_and_live_configuration(self):
        result = PushChannel(mock=True).send("Hello", "device-token")
        self.assertTrue(result.success)
        self.assertTrue(result.provider_message_id.startswith("mock-push-"))
        live = PushChannel(config={}, mock=False)
        self.assertIn("Firebase project ID", live.missing_config())
        self.assertIn("Firebase service account JSON", live.missing_config())

    def test_whatsapp_requires_an_approved_template_in_live_mode(self):
        channel = WhatsAppChannel(config={}, mock=False)
        self.assertIn("Approved template SID", channel.missing_config())

    def test_whatsapp_live_send_includes_configured_status_callback(self):
        channel = WhatsAppChannel(
            config={
                "account_sid": "AC-test",
                "auth_token": "test-token",
                "from_number": "whatsapp:+15551234567",
                "template_sid": "HX-test",
                "status_callback_url": "https://janconnect.example/webhooks/WhatsApp",
            },
            mock=False,
        )
        with (
            patch(
                "app.services.channels.whatsapp_channel._post",
                return_value={"sid": "SM-test"},
            ) as post,
        ):
            result = channel.send("Test only", "+15557654321")

        self.assertTrue(result.success)
        self.assertEqual(result.provider_message_id, "SM-test")
        payload = parse_qs(post.call_args.args[1].decode())
        self.assertEqual(
            payload["StatusCallback"],
            ["https://janconnect.example/webhooks/WhatsApp"],
        )


class PhoneTests(unittest.TestCase):
    def test_normalize_phone(self):
        self.assertEqual(normalize_phone("98765 43210"), "+919876543210")
        self.assertEqual(normalize_phone("09876543210"), "+919876543210")
        self.assertEqual(normalize_phone("+1 (555) 123-4567"), "+15551234567")


class MessageRuleTests(unittest.TestCase):
    def test_personalize_placeholders(self):
        text = "Hello [Name] from {city}. Camp in [Area]. [Link]"
        self.assertEqual(
            personalize(text, member()),
            "Hello Asha from Mysuru. Camp in Mysuru. [Link]",
        )

    def test_personalize_fallbacks(self):
        self.assertEqual(
            personalize("Hi [Name] from [City]", member(name="", city=None)),
            "Hi friend from your area",
        )

    def test_route_prefers_preferred_channel(self):
        self.assertEqual(
            route_for_member(member(preferred_channel="Email"), ["SMS", "Email"]),
            ("Email", "asha@example.com"),
        )

    def test_route_falls_back_when_not_reachable(self):
        self.assertEqual(
            route_for_member(member(preferred_channel="SMS", phone=None), ["SMS", "Email"]),
            ("Email", "asha@example.com"),
        )
        self.assertIsNone(route_for_member(member(phone=None), ["SMS"]))

    def test_route_ignores_unsupported_preferred_channel(self):
        self.assertEqual(
            route_for_member(member(preferred_channel="WhatsApp"), ["SMS"]),
            ("SMS", "9876543210"),
        )

    def test_push_route_requires_a_registered_device(self):
        person = member(preferred_channel="Push", phone=None, email=None)
        self.assertIsNone(route_for_member(person, ["Push"]))
        self.assertEqual(
            route_for_member(person, ["Push"], push_available=True),
            ("Push", "push-member:9"),
        )

    def test_supported_channels(self):
        self.assertEqual(
            supported_campaign_channels(["email", "WhatsApp", "SMS", "Email"]),
            ["Email", "WhatsApp", "SMS"],
        )

    def test_pick_content_prefers_language_then_segment_then_channel(self):
        items = [
            content(1, "English"),
            content(2, "Kannada", "All", "Email"),
            content(3, "Kannada", "Farmers", "SMS"),
            content(4, "Kannada", "All", "SMS"),
        ]
        self.assertEqual(pick_content(items, "Kannada", "SMS", ["Farmers"]).id, 3)
        self.assertEqual(pick_content(items, "Kannada", "SMS", []).id, 4)
        self.assertEqual(pick_content(items, "Kannada", "Email", []).id, 2)

    def test_pick_content_falls_back_to_english(self):
        items = [content(1, "English")]
        self.assertEqual(pick_content(items, "Tamil", "SMS", []).id, 1)
        self.assertIsNone(pick_content([content(9, "Hindi")], "Tamil", "SMS", []))


if __name__ == "__main__":
    unittest.main()