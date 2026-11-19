import base64
import hashlib
import json
import unittest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import urlencode

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import BackgroundTasks, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.requests import Request
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.core.config import settings
from app.core.security import create_access_token
from app.models.audience_member import AudienceMember
from app.models.automation_execution import AutomationExecution
from app.models.automation_rule import AutomationRule
from app.models.campaign import Campaign
from app.models.ai_content import CampaignContent
from app.models.channel_setting import ChannelSetting
from app.models.engagement_event import EngagementEvent
from app.models.feedback import Feedback
from app.models.message import Message
from app.models.push_device import PushDevice
from app.models.segment import Segment
from app.models.tracked_link import TrackedLink
from app.models.role import Role
from app.models.user import User
from app.routers.analytics import (
    _build_dashboard,
    analytics_dashboard,
    export_analytics_pdf,
)
from app.routers.auth import (
    get_current_user,
    logout_user,
    register_user,
    require_role,
)
from app.routers.delivery import retry_message
from app.routers.engagement import (
    FeedbackReplyRequest,
    FeedbackRequest,
    _sentiment,
    campaign_engagement,
    list_feedback,
    reply_to_feedback,
    redirect_tracked_link,
    resolve_feedback,
    submit_feedback,
    track_open,
    track_click,
)
from app.routers.announcements import (
    PushDeviceRegistration,
    register_push_device,
)
from app.routers.scheduling import ScheduleRequest, schedule_campaign
from app.routers.webhooks import _twilio_signature, provider_webhook
from app.services.channel_secrets import encrypt_config
from app.services.channels.base import SendResult
from app.services.messaging import (
    _fallback_after_failure,
    _next_recurrence,
    _send_message,
    _tracked_message_content,
)
from app.services.automation import queue_due_followups
from app.services.scheduler import run_scheduler_once
from app.services.segment_rule_engine import build_segment_query
from app.routers.segments import list_segments
from app.schemas.auth import RegisterRequest


class Milestone3DeliveryTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(engine)
        self.Session = sessionmaker(bind=engine)
        self.session = self.Session()
        role = Role(name="Campaign Manager", description="Test role")
        self.session.add(role)
        self.session.flush()
        self.user = User(
            name="Test Manager",
            email="manager@example.test",
            organization_name="Test Org",
            password_hash="not-a-real-password-hash",
            role_id=role.id,
        )
        self.member = AudienceMember(
            name="Asha",
            email="asha@example.test",
            phone="+919876543210",
            preferred_language="English",
            preferred_channel="Email",
            consent_status=True,
        )
        self.session.add_all([self.user, self.member])
        self.session.flush()
        self.campaign = Campaign(
            title="Community health update",
            campaign_type="Awareness",
            created_by=self.user.id,
            channels=["Email", "SMS"],
            status="Completed",
        )
        self.session.add(self.campaign)
        self.session.flush()
        self.message = Message(
            campaign_id=self.campaign.id,
            audience_member_id=self.member.id,
            channel="Email",
            recipient=self.member.email,
            language="English",
            content="Read the https://example.test/guide",
            status="Sent",
            attempts=1,
            tracking_id="550e8400-e29b-41d4-a716-446655440000",
            provider_message_id="provider-1",
        )
        self.session.add(self.message)
        self.session.commit()

    def tearDown(self):
        self.session.close()

    @staticmethod
    def request():
        return Request({"type": "http", "headers": [(b"user-agent", b"test-client")]})

    def test_feedback_records_sentiment_and_engagement(self):
        result = submit_feedback(
            FeedbackRequest(
                tracking_id=self.message.tracking_id,
                rating=1,
                comment="This was confusing and difficult.",
            ),
            self.request(),
            self.session,
        )

        feedback = self.session.query(Feedback).one()
        events = self.session.query(EngagementEvent).all()
        self.assertEqual(result["sentiment"], "negative")
        self.assertEqual(feedback.sentiment, "negative")
        self.assertEqual({event.event_type for event in events}, {"participate", "reply"})

    def test_records_open_event_from_tracking_pixel(self):
        response = track_open(
            self.message.tracking_id,
            self.request(),
            self.session,
        )

        self.assertEqual(response.media_type, "image/gif")
        self.assertEqual(
            self.session.query(EngagementEvent).one().event_type,
            "open",
        )

    def test_campaign_and_segment_survive_a_new_database_session(self):
        segment = Segment(
            name="Persistent test segment",
            filter_rules={"logic": "AND", "rules": []},
        )
        self.session.add(segment)
        self.session.commit()
        segment_id = segment.id
        campaign_id = self.campaign.id

        self.session.close()
        self.session = self.Session()

        persisted_segment = self.session.get(Segment, segment_id)
        persisted_campaign = self.session.get(Campaign, campaign_id)
        self.assertEqual(persisted_segment.name, "Persistent test segment")
        self.assertEqual(persisted_campaign.title, "Community health update")

    def test_analytics_segment_filter_uses_saved_dynamic_rules(self):
        self.member.city = "Chennai"
        segment = Segment(
            name="Chennai recipients",
            filter_rules={
                "logic": "AND",
                "rules": [
                    {"field": "city", "operator": "equals", "value": "Chennai"}
                ],
            },
        )
        self.session.add(segment)
        self.session.commit()

        report = _build_dashboard(
            self.session,
            None,
            None,
            None,
            segment.id,
            None,
            None,
        )

        self.assertEqual(report["kpis"]["messages_sent"], 1)
        self.assertEqual(report["segments"], [
            {"id": segment.id, "name": "Chennai recipients", "reach": 1}
        ])

    def test_authentication_and_role_guard_reject_unauthorized_access(self):
        with self.assertRaises(HTTPException) as unauthenticated:
            get_current_user(credentials=None, db=self.session)
        self.assertEqual(unauthenticated.exception.status_code, 401)

        manager_guard = require_role("Admin", "Campaign Manager")
        self.assertIs(manager_guard(current_user=self.user), self.user)

        communication_role = Role(
            name="Communication Team",
            description="Test communication role",
        )
        self.session.add(communication_role)
        self.session.flush()
        communication_user = User(
            name="Test Communicator",
            email="communicator@example.test",
            organization_name="Test Org",
            password_hash="not-a-real-password-hash",
            role_id=communication_role.id,
            role=communication_role,
        )

        with self.assertRaises(HTTPException) as forbidden:
            manager_guard(current_user=communication_user)
        self.assertEqual(forbidden.exception.status_code, 403)

    def test_logout_revokes_existing_token_without_revoking_new_token(self):
        token = create_access_token(self.user.id, self.user.token_version)
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials=token,
        )
        self.assertIs(
            get_current_user(credentials=credentials, db=self.session),
            self.user,
        )

        response = logout_user(current_user=self.user, db=self.session)
        self.assertEqual(response.status_code, 204)

        with self.assertRaises(HTTPException) as revoked:
            get_current_user(credentials=credentials, db=self.session)
        self.assertEqual(revoked.exception.status_code, 401)

        new_token = create_access_token(self.user.id, self.user.token_version)
        new_credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials=new_token,
        )
        self.assertIs(
            get_current_user(credentials=new_credentials, db=self.session),
            self.user,
        )

    def test_public_registration_cannot_assign_admin_or_unknown_roles(self):
        for role_name in ("Admin", "Platform Owner"):
            payload = RegisterRequest(
                name="New user",
                email=f"{role_name.lower().replace(' ', '.')}@example.com",
                phone="+15551234567",
                organization_name="Test Org",
                password="SecurePass1!",
                role=role_name,
            )
            with self.subTest(role=role_name):
                with self.assertRaises(HTTPException) as forbidden:
                    register_user(payload=payload, db=self.session)
                self.assertEqual(forbidden.exception.status_code, 403)

    def test_push_device_is_encrypted_and_linked_using_message_reference(self):
        token = "firebase-device-token-value-123456789"
        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            result = register_push_device(
                PushDeviceRegistration(
                    token=token,
                    platform="web",
                    tracking_id=self.message.tracking_id,
                ),
                self.session,
            )

        device = self.session.query(PushDevice).one()
        self.assertTrue(result["linked_to_recipient"])
        self.assertEqual(device.audience_member_id, self.member.id)
        self.assertNotIn(token, device.encrypted_token)
        self.assertEqual(device.token_hash, hashlib.sha256(token.encode()).hexdigest())

    def test_automation_queues_one_approved_unopened_followup(self):
        self.message.sent_at = datetime.utcnow() - timedelta(days=2)
        self.session.add_all(
            [
                ChannelSetting(
                    channel="SMS",
                    enabled=True,
                    mode="mock",
                    config={"provider": "twilio"},
                ),
                CampaignContent(
                    campaign_id=self.campaign.id,
                    created_by=self.user.id,
                    language="English",
                    segment="All",
                    channel="SMS",
                    text="Reminder for {name}",
                    status="Approved",
                ),
                AutomationRule(
                    campaign_id=self.campaign.id,
                    created_by=self.user.id,
                    source_channel="Email",
                    fallback_channel="SMS",
                    unopened_hours=24,
                    enabled=True,
                ),
            ]
        )
        self.session.commit()

        queued = queue_due_followups(session_factory=self.Session)
        self.session.expire_all()

        self.assertEqual(queued, {self.campaign.id})
        followup = (
            self.session.query(Message)
            .filter(Message.automated.is_(True))
            .one()
        )
        self.assertEqual(followup.channel, "SMS")
        self.assertEqual(followup.content, "Reminder for Asha")
        self.assertEqual(self.session.query(AutomationExecution).count(), 1)
        self.assertEqual(queue_due_followups(session_factory=self.Session), set())

    def test_feedback_monitor_filters_resolves_and_replies(self):
        submit_feedback(
            FeedbackRequest(
                tracking_id=self.message.tracking_id,
                rating=1,
                comment="The clinic location was confusing?",
            ),
            self.request(),
            self.session,
        )
        feedback = self.session.query(Feedback).one()

        report = list_feedback(
            sentiment="negative",
            language="English",
            campaign_id=self.campaign.id,
            page=1,
            page_size=20,
            db=self.session,
            user=self.user,
        )
        self.assertEqual(report["total"], 1)
        self.assertEqual(report["items"][0]["id"], feedback.id)
        self.assertEqual(report["common_questions"], ["The clinic location was confusing?"])

        result = resolve_feedback(feedback.id, True, self.session, self.user)
        self.assertTrue(result["is_resolved"])

        self.session.add(
            ChannelSetting(
                channel="Email",
                enabled=True,
                mode="mock",
                config={},
            )
        )
        self.session.commit()
        reply = reply_to_feedback(
            feedback.id,
            FeedbackReplyRequest(message="Thank you. The clinic is at the community hall."),
            self.session,
            self.user,
        )
        self.assertEqual(reply["status"], "Sent")
        self.assertEqual(self.session.query(Message).count(), 2)

    def test_feedback_reply_respects_withdrawn_consent(self):
        submit_feedback(
            FeedbackRequest(tracking_id=self.message.tracking_id, rating=1),
            self.request(),
            self.session,
        )
        self.member.consent_status = False
        self.session.commit()

        with self.assertRaises(HTTPException) as raised:
            reply_to_feedback(
                self.session.query(Feedback).one().id,
                FeedbackReplyRequest(message="We will follow up."),
                self.session,
                self.user,
            )
        self.assertEqual(raised.exception.status_code, 409)

    def test_signed_stop_webhook_withdraws_consent(self):
        body = urlencode(
            {
                "MessageSid": "SM-inbound",
                "From": "+919876543210",
                "To": "+911234567890",
                "Body": "STOP!",
            }
        ).encode()
        url = "https://example.test/webhooks/SMS"
        values = {
            "MessageSid": ["SM-inbound"],
            "From": ["+919876543210"],
            "To": ["+911234567890"],
            "Body": ["STOP!"],
        }
        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            config = encrypt_config(
                {
                    "auth_token": "twilio-test-token",
                    "status_callback_url": url,
                },
                {"auth_token"},
            )
        self.session.add(
            ChannelSetting(
                channel="SMS",
                enabled=True,
                mode="live",
                config=config,
            )
        )
        self.message.channel = "SMS"
        self.message.recipient = self.member.phone
        self.session.commit()
        signature = _twilio_signature(url, values, "twilio-test-token")
        scope = {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "https",
            "server": ("example.test", 443),
            "client": ("127.0.0.1", 1234),
            "root_path": "",
            "path": "/webhooks/SMS",
            "raw_path": b"/webhooks/SMS",
            "query_string": b"",
            "headers": [
                (b"content-type", b"application/x-www-form-urlencoded"),
                (b"x-twilio-signature", signature.encode()),
            ],
        }

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            response = asyncio.run(
                provider_webhook("SMS", Request(scope, receive), self.session)
            )

        self.assertEqual(response.status_code, 204)
        self.assertFalse(self.member.consent_status)
        self.assertEqual(self.session.query(EngagementEvent).one().event_type, "reply")

    def test_signed_whatsapp_inbound_reply_records_feedback_and_opt_out(self):
        url = "https://example.test/webhooks/WhatsApp"
        values = {
            "MessageSid": ["SM-inbound-whatsapp"],
            "From": ["whatsapp:+919876543210"],
            "To": ["whatsapp:+911234567890"],
            "Body": ["STOP"],
        }
        body = urlencode({key: items[0] for key, items in values.items()}).encode()
        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            config = encrypt_config(
                {
                    "auth_token": "twilio-test-token",
                    "status_callback_url": url,
                },
                {"auth_token"},
            )
        self.session.add(
            ChannelSetting(
                channel="WhatsApp",
                enabled=True,
                mode="live",
                config=config,
            )
        )
        self.message.channel = "WhatsApp"
        self.message.recipient = self.member.phone
        self.message.status = "Sent"
        self.session.commit()
        signature = _twilio_signature(url, values, "twilio-test-token")
        scope = {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "https",
            "server": ("example.test", 443),
            "client": ("127.0.0.1", 1234),
            "root_path": "",
            "path": "/webhooks/WhatsApp",
            "raw_path": b"/webhooks/WhatsApp",
            "query_string": b"",
            "headers": [
                (b"content-type", b"application/x-www-form-urlencoded"),
                (b"x-twilio-signature", signature.encode()),
            ],
        }

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            response = asyncio.run(
                provider_webhook("WhatsApp", Request(scope, receive), self.session)
            )

        self.assertEqual(response.status_code, 204)
        self.assertFalse(self.member.consent_status)
        self.assertEqual(self.session.query(EngagementEvent).one().event_type, "reply")
        self.assertEqual(self.session.query(Feedback).one().comments, "STOP")

    def test_signed_twilio_whatsapp_callback_updates_delivery_without_regression(self):
        url = "https://app.example.test/webhooks/WhatsApp"
        self.message.channel = "WhatsApp"
        self.message.provider_message_id = "whatsapp-message-1"
        self.message.status = "Sent"
        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            config = encrypt_config(
                {
                    "auth_token": "twilio-test-token",
                    "status_callback_url": url,
                },
                {"auth_token"},
            )
        self.session.add(
            ChannelSetting(
                channel="WhatsApp",
                enabled=True,
                mode="live",
                config=config,
            )
        )
        self.session.commit()

        def send_callback(status_value):
            values = {
                "MessageSid": ["whatsapp-message-1"],
                "MessageStatus": [status_value],
            }
            body = urlencode(
                {key: items[0] for key, items in values.items()}
            ).encode()
            signature = _twilio_signature(url, values, "twilio-test-token")
            scope = {
                "type": "http",
                "http_version": "1.1",
                "method": "POST",
                "scheme": "https",
                "server": ("app.example.test", 443),
                "client": ("127.0.0.1", 1234),
                "root_path": "",
                "path": "/webhooks/WhatsApp",
                "raw_path": b"/webhooks/WhatsApp",
                "query_string": b"",
                "headers": [
                    (b"content-type", b"application/x-www-form-urlencoded"),
                    (b"x-twilio-signature", signature.encode()),
                ],
            }

            async def receive():
                return {"type": "http.request", "body": body, "more_body": False}

            return asyncio.run(
                provider_webhook(
                    "WhatsApp",
                    Request(scope, receive),
                    self.session,
                )
            )

        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            delivered = send_callback("delivered")
            self.assertEqual(delivered.status_code, 204)
            self.assertEqual(self.message.status, "Delivered")

            late_failure = send_callback("failed")
            self.assertEqual(late_failure.status_code, 204)

        self.assertEqual(self.message.status, "Delivered")

    def test_signed_sendgrid_webhook_updates_delivery_without_regression(self):
        private_key = ec.generate_private_key(ec.SECP256R1())
        public_key = private_key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode()
        self.message.provider_message_id = "sendgrid-message-1"
        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            sendgrid_config = encrypt_config(
                {
                    "provider": "sendgrid",
                    "sendgrid_webhook_public_key": public_key,
                },
                {"sendgrid_webhook_public_key"},
            )
        self.session.add(
            ChannelSetting(
                channel="Email",
                enabled=True,
                mode="live",
                config=sendgrid_config,
            )
        )
        self.session.commit()

        timestamp = "1730000000"
        body = json.dumps(
            [
                {
                    "sg_message_id": "sendgrid-message-1",
                    "event": "delivered",
                    "custom_args": {
                        "janconnect_message_id": str(self.message.id)
                    },
                }
            ]
        ).encode()
        signature = base64.b64encode(
            private_key.sign(
                timestamp.encode() + body,
                ec.ECDSA(hashes.SHA256()),
            )
        ).decode()
        scope = {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "https",
            "server": ("example.test", 443),
            "client": ("127.0.0.1", 1234),
            "root_path": "",
            "path": "/webhooks/Email",
            "raw_path": b"/webhooks/Email",
            "query_string": b"",
            "headers": [
                (b"content-type", b"application/json"),
                (
                    b"x-twilio-email-event-webhook-signature",
                    signature.encode(),
                ),
                (
                    b"x-twilio-email-event-webhook-timestamp",
                    timestamp.encode(),
                ),
            ],
        }

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            response = asyncio.run(
                provider_webhook("Email", Request(scope, receive), self.session)
            )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.message.status, "Delivered")
        self.assertIsNotNone(self.message.delivered_at)

        body = json.dumps(
            [
                {
                    "sg_message_id": "sendgrid-message-1",
                    "event": "bounce",
                    "custom_args": {
                        "janconnect_message_id": str(self.message.id)
                    },
                }
            ]
        ).encode()
        signature = base64.b64encode(
            private_key.sign(
                timestamp.encode() + body,
                ec.ECDSA(hashes.SHA256()),
            )
        ).decode()
        scope["headers"][-2] = (
            b"x-twilio-email-event-webhook-signature",
            signature.encode(),
        )

        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            response = asyncio.run(
                provider_webhook("Email", Request(scope, receive), self.session)
            )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.message.status, "Delivered")

    def test_fast2sms_webhook_token_updates_delivery_status(self):
        self.message.channel = "SMS"
        self.message.recipient = self.member.phone
        self.message.provider_message_id = "fast2sms-request-1"
        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            fast2sms_config = encrypt_config(
                {"provider": "fast2sms", "webhook_token": "callback-token"},
                {"webhook_token"},
            )
        self.session.add(
            ChannelSetting(
                channel="SMS",
                enabled=True,
                mode="live",
                config=fast2sms_config,
            )
        )
        self.session.commit()

        body = json.dumps(
            {
                "request_id": "fast2sms-request-1",
                "delivery_status": "DELIVRD",
            }
        ).encode()
        scope = {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "https",
            "server": ("example.test", 443),
            "client": ("127.0.0.1", 1234),
            "root_path": "",
            "path": "/webhooks/SMS",
            "raw_path": b"/webhooks/SMS",
            "query_string": b"",
            "headers": [
                (b"content-type", b"application/json"),
                (b"x-webhook-token", b"callback-token"),
            ],
        }

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        with patch.object(settings, "CHANNEL_ENCRYPTION_KEY", "test-encryption-key"):
            response = asyncio.run(
                provider_webhook("SMS", Request(scope, receive), self.session)
            )

        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.message.status, "Delivered")

    def test_tracking_click_only_redirects_to_a_message_link(self):
        response = track_click(
            self.message.tracking_id,
            self.request(),
            "https://example.test/guide",
            self.session,
        )
        self.assertEqual(response.status_code, 307)
        self.assertEqual(self.session.query(EngagementEvent).one().event_type, "click")

        with self.assertRaises(HTTPException) as raised:
            track_click(
                self.message.tracking_id,
                self.request(),
                "https://attacker.example/",
                self.session,
            )
        self.assertEqual(raised.exception.status_code, 403)

    def test_open_tracking_events_match_recently_opened_segments(self):
        segment = Segment(
            name="Recently opened test segment",
            filter_rules={
                "logic": "AND",
                "rules": [
                    {
                        "field": "engagement_history",
                        "operator": "opened_in_last_days",
                        "value": 30,
                    }
                ],
            },
        )
        self.session.add(segment)
        self.session.commit()

        query = build_segment_query(self.session, segment.filter_rules)
        self.assertEqual(query.count(), 0)

        self.session.add(
            EngagementEvent(
                message_id=self.message.id,
                campaign_id=self.campaign.id,
                event_type="click",
                language="English",
            )
        )
        self.session.commit()
        self.assertEqual(query.count(), 0)

        self.session.add(
            EngagementEvent(
                message_id=self.message.id,
                campaign_id=self.campaign.id,
                event_type="open",
                language="English",
            )
        )
        self.session.commit()
        self.assertEqual(query.count(), 1)

    def test_invalid_saved_segment_rules_do_not_appear_as_zero_members(self):
        self.session.add(
            Segment(
                name="Invalid rules test segment",
                filter_rules={
                    "logic": "AND",
                    "rules": [
                        {
                            "field": "unsupported_field",
                            "operator": "equals",
                            "value": "value",
                        }
                    ],
                },
            )
        )
        self.session.commit()

        response = list_segments(
            page=1,
            page_size=10,
            search="Invalid rules test segment",
            db=self.session,
        )

        result = response["segments"][0]
        self.assertIsNone(result["member_count"])
        self.assertIn("Unsupported segment field", result["member_count_error"])

    def test_short_tracked_links_redirect_and_record_click(self):
        outbound = _tracked_message_content(self.session, self.message)
        tracked = self.session.query(TrackedLink).one()
        self.assertIn(f"/t/{tracked.code}", outbound)

        response = redirect_tracked_link(tracked.code, self.request(), self.session)

        self.assertEqual(response.status_code, 307)
        self.assertEqual(response.headers["location"], "https://example.test/guide")
        self.assertEqual(
            self.session.query(EngagementEvent).one().target_url,
            "https://example.test/guide",
        )

    def test_sent_message_gets_a_tracked_feedback_link(self):
        class CaptureChannel:
            mock = True

            def send(self, content, recipient, **options):
                self.content = content
                self.recipient = recipient
                return SendResult(True, "mock-capture")

        channel = CaptureChannel()
        original_content = self.message.content
        with patch.object(settings, "PUBLIC_FRONTEND_URL", "https://front.example"):
            result = _send_message(self.session, channel, self.message, self.campaign)

        tracked = self.session.query(TrackedLink).filter(
            TrackedLink.target_url.like("%/feedback?tracking_id=%")
        ).one()
        self.assertTrue(result.success)
        self.assertIn(f"/t/{tracked.code}", channel.content)
        self.assertIn(f"tracking_id={self.message.tracking_id}", tracked.target_url)
        self.assertEqual(self.message.content, original_content)

    def test_analytics_aggregates_unique_engagements(self):
        self.session.add_all(
            [
                EngagementEvent(
                    message_id=self.message.id,
                    campaign_id=self.campaign.id,
                    event_type="open",
                    language="English",
                ),
                EngagementEvent(
                    message_id=self.message.id,
                    campaign_id=self.campaign.id,
                    event_type="open",
                    language="English",
                ),
                EngagementEvent(
                    message_id=self.message.id,
                    campaign_id=self.campaign.id,
                    event_type="click",
                    language="English",
                ),
            ]
        )
        self.session.commit()

        report = analytics_dashboard(
            campaign_id=self.campaign.id,
            channel=None,
            language=None,
            segment_id=None,
            from_date=None,
            to_date=None,
            db=self.session,
            user=self.user,
        )
        self.assertEqual(report["kpis"]["messages_sent"], 1)
        self.assertEqual(report["kpis"]["reach"], 1)
        self.assertEqual(report["events"]["opens"], 1)
        self.assertEqual(report["kpis"]["open_rate"], 100)
        self.assertEqual(report["kpis"]["eligible"], 1)
        self.assertEqual(report["kpis"]["messages_delivered"], 0)
        self.assertEqual(report["funnel"][0], {"label": "Audience represented", "value": 1})
        self.assertEqual(report["funnel"][1], {"label": "Eligible delivery records", "value": 1})

    def test_analytics_pdf_export_contains_report_without_recipient_details(self):
        response = export_analytics_pdf(
            campaign_id=self.campaign.id,
            channel=None,
            language=None,
            segment_id=None,
            from_date=None,
            to_date=None,
            db=self.session,
            user=self.user,
        )

        self.assertEqual(response.media_type, "application/pdf")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.body.startswith(b"%PDF-"))
        self.assertIn(b"attachment; filename=", response.headers["content-disposition"].encode())
        self.assertNotIn(self.member.email.encode(), response.body)

    def test_campaign_report_counts_each_message_once_as_responded(self):
        self.session.add_all(
            [
                EngagementEvent(
                    message_id=self.message.id,
                    campaign_id=self.campaign.id,
                    event_type="reply",
                ),
                EngagementEvent(
                    message_id=self.message.id,
                    campaign_id=self.campaign.id,
                    event_type="participate",
                ),
            ]
        )
        self.session.commit()

        report = campaign_engagement(self.campaign.id, self.session, self.user)

        self.assertEqual(report["events"]["responded"], 1)
        self.assertEqual(report["response_rate"], 100)

    def test_retry_queues_failed_message_but_respects_attempt_limit(self):
        self.message.status = "Failed"
        self.message.attempts = 2
        self.message.next_attempt_at = datetime.utcnow()
        self.session.commit()
        tasks = BackgroundTasks()

        result = retry_message(self.message.id, tasks, self.session, self.user)

        self.assertEqual(result["status"], "Queued")
        self.assertEqual(self.message.attempts, 2)
        self.assertIsNone(self.message.next_attempt_at)
        self.assertEqual(len(tasks.tasks), 1)

        self.message.status = "Failed"
        self.message.attempts = 3
        self.session.commit()
        with self.assertRaises(HTTPException) as raised:
            retry_message(self.message.id, BackgroundTasks(), self.session, self.user)
        self.assertEqual(raised.exception.status_code, 409)

    def test_sentiment_uses_rating_when_comment_has_no_signal(self):
        self.assertEqual(_sentiment("Okay", 5), ("positive", 2 / 3))

    def test_channel_failure_falls_back_in_campaign_order_and_cancels_retry(self):
        self.campaign.channels = ["WhatsApp", "SMS", "Email"]
        whatsapp_content = CampaignContent(
            campaign_id=self.campaign.id,
            created_by=self.user.id,
            language="English",
            segment="All",
            channel="WhatsApp",
            text="Approved WhatsApp template message",
            status="Approved",
        )
        sms_content = CampaignContent(
            campaign_id=self.campaign.id,
            created_by=self.user.id,
            language="English",
            segment="All",
            channel="SMS",
            text="Approved SMS fallback",
            status="Approved",
        )
        self.session.add_all(
            [
                whatsapp_content,
                sms_content,
                ChannelSetting(
                    channel="SMS",
                    enabled=True,
                    mode="mock",
                    config={},
                ),
            ]
        )
        self.message.channel = "WhatsApp"
        self.message.status = "Failed"
        self.message.next_attempt_at = datetime.now()
        self.session.commit()

        used_fallback = _fallback_after_failure(
            self.session, self.campaign, self.message
        )
        fallback = (
            self.session.query(Message)
            .filter(Message.id != self.message.id)
            .one()
        )

        self.assertTrue(used_fallback)
        self.assertEqual(fallback.channel, "SMS")
        self.assertEqual(fallback.status, "Sent")
        self.assertIsNone(self.message.next_attempt_at)

    def test_schedule_converts_named_timezone_to_utc(self):
        from datetime import timedelta, timezone

        from app.models.segment import Segment

        segment = Segment(name="All residents", filter_rules={})
        self.session.add(segment)
        self.session.flush()
        self.campaign.status = "Approved"
        self.campaign.channels = ["Email"]
        self.campaign.target_segments = [segment.id]
        content = CampaignContent(
            campaign_id=self.campaign.id,
            created_by=self.user.id,
            language="English",
            segment="All",
            channel="Email",
            text="Important community update",
            status="Approved",
        )
        self.session.add_all(
            [
                content,
                ChannelSetting(
                    channel="Email",
                    enabled=True,
                    mode="mock",
                    config={},
                ),
            ]
        )
        self.session.commit()
        send_at = datetime.now(timezone.utc) + timedelta(days=1)

        result = schedule_campaign(
            self.campaign.id,
            ScheduleRequest(send_at=send_at, timezone="Asia/Kolkata"),
            self.session,
            self.user,
        )

        self.assertEqual(result["status"], "Scheduled")
        self.assertEqual(self.campaign.schedule_timezone, "Asia/Kolkata")
        self.assertEqual(
            self.campaign.start_date,
            send_at.astimezone(timezone.utc).replace(tzinfo=None),
        )

    def test_schedule_rejects_unapproved_campaign(self):
        from datetime import timedelta, timezone

        self.campaign.status = "Draft"
        self.session.commit()

        with self.assertRaises(HTTPException) as rejected:
            schedule_campaign(
                self.campaign.id,
                ScheduleRequest(
                    send_at=datetime.now(timezone.utc) + timedelta(days=1),
                    timezone="UTC",
                ),
                self.session,
                self.user,
            )

        self.assertEqual(rejected.exception.status_code, 409)
        self.assertIn("Only approved", rejected.exception.detail)

    def test_schedule_rejects_approved_campaign_without_approved_content(self):
        from datetime import timedelta, timezone

        segment = Segment(name="No approved content", filter_rules={})
        self.session.add(segment)
        self.session.flush()
        self.campaign.status = "Approved"
        self.campaign.channels = ["Email"]
        self.campaign.target_segments = [segment.id]
        self.session.commit()

        with self.assertRaises(HTTPException) as rejected:
            schedule_campaign(
                self.campaign.id,
                ScheduleRequest(
                    send_at=datetime.now(timezone.utc) + timedelta(days=1),
                    timezone="UTC",
                ),
                self.session,
                self.user,
            )

        self.assertEqual(rejected.exception.status_code, 409)
        self.assertIn("approved content", rejected.exception.detail.lower())

    def test_cancelled_campaign_failed_message_is_not_automatically_retried(self):
        self.campaign.status = "Cancelled"
        self.message.status = "Failed"
        self.message.attempts = 1
        self.message.next_attempt_at = datetime.utcnow() - timedelta(seconds=1)
        self.session.commit()

        run_scheduler_once(session_factory=self.Session)

        self.session.expire_all()
        persisted_message = self.session.get(Message, self.message.id)
        self.assertEqual(persisted_message.status, "Failed")
        self.assertIsNotNone(persisted_message.next_attempt_at)

    def test_daily_recurrence_preserves_local_time_across_dst(self):
        from datetime import datetime

        self.campaign.recurrence = "daily"
        self.campaign.schedule_timezone = "America/New_York"
        self.campaign.start_date = datetime(2024, 3, 9, 14)

        next_run = _next_recurrence(self.campaign, datetime(2024, 3, 9, 15))

        self.assertEqual(next_run, datetime(2024, 3, 10, 13))

if __name__ == "__main__":
    unittest.main()
