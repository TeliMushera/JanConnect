import unittest
from unittest.mock import patch

from app.core.config import settings
from app.routers.channels import _serialize
from app.services.channel_secrets import decrypt_config, encrypt_config


class ChannelSecretTests(unittest.TestCase):
    def test_secret_values_are_encrypted_and_round_trip(self):
        config = {"auth_token": "private-token", "sender": "demo"}
        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            encrypted = encrypt_config(config, {"auth_token"})
            self.assertNotIn("private-token", encrypted["auth_token"])
            self.assertEqual(
                decrypt_config(encrypted, {"auth_token"}),
                config,
            )

    def test_secrets_cannot_be_saved_without_encryption_key(self):
        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", ""):
            with self.assertRaisesRegex(RuntimeError, "CHANNEL_ENCRYPTION_KEY"):
                encrypt_config({"auth_token": "private-token"}, {"auth_token"})

    def test_channel_settings_never_serialize_email_or_sms_secrets(self):
        email = type(
            "Setting",
            (),
            {
                "enabled": True,
                "mode": "live",
                "config": {
                    "smtp_password": "smtp-secret",
                    "sendgrid_api_key": "sendgrid-secret",
                    "sendgrid_webhook_public_key": "verification-key",
                },
                "updated_at": None,
            },
        )()
        sms = type(
            "Setting",
            (),
            {
                "enabled": True,
                "mode": "live",
                "config": {
                    "auth_token": "twilio-secret",
                    "api_key": "fast2sms-secret",
                    "webhook_token": "callback-secret",
                },
                "updated_at": None,
            },
        )()

        email_config = _serialize("Email", email)["config"]
        sms_config = _serialize("SMS", sms)["config"]

        self.assertEqual(email_config["smtp_password"], "********")
        self.assertEqual(email_config["sendgrid_api_key"], "********")
        self.assertEqual(
            email_config["sendgrid_webhook_public_key"], "********"
        )
        self.assertEqual(sms_config["auth_token"], "********")
        self.assertEqual(sms_config["api_key"], "********")
        self.assertEqual(sms_config["webhook_token"], "********")


if __name__ == "__main__":
    unittest.main()
