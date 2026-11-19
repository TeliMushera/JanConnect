import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.audience_member import AudienceMember
from app.models.campaign import Campaign
from app.models.channel_setting import ChannelSetting
from app.models.message import Message
from app.models.role import Role
from app.models.segment import Segment
from app.models.user import User
from app.models.ai_content import (
    CampaignContent,
    ContentReview,
    GeneratedContent,
)
from app.routers.ai import approve_content
from app.schemas.ai import ApprovalRequest
from app.services.messaging import (
    _approved_contents,
    _ensure_campaign_content,
    build_preview,
    prepare_send,
)


class CampaignLaunchPreviewTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(engine)
        self.Session = sessionmaker(bind=engine)
        self.db = self.Session()
        role = Role(name="Campaign Manager", description="Test role")
        self.db.add(role)
        self.db.flush()
        self.user = User(
            name="Test Manager",
            email="launch-manager@example.test",
            organization_name="Test Org",
            password_hash="not-a-real-password-hash",
            role_id=role.id,
        )
        self.db.add(self.user)
        self.segment = Segment(
            name="Launch test segment",
            filter_rules={
                "logic": "AND",
                "rules": [
                    {"field": "occupation", "operator": "equals", "value": "Student"}
                ],
            },
        )
        self.db.add(self.segment)
        self.db.flush()
        self.campaign = Campaign(
            title="Launch preview test",
            campaign_type="Awareness",
            created_by=self.user.id,
            target_segments=[self.segment.id],
            channels=["Email"],
            status="Approved",
        )
        self.db.add(self.campaign)
        self.members = [
            AudienceMember(
                name=f"Recipient {index}",
                email=f"recipient{index}@example.test",
                occupation="Student",
                preferred_language="English",
                preferred_channel="Email",
                consent_status=index < 4,
            )
            for index in range(1, 6)
        ]
        self.db.add_all(self.members)
        self.db.add(
            ChannelSetting(
                channel="Email",
                enabled=True,
                mode="mock",
                config={},
                updated_by=self.user.id,
            )
        )
        self.db.commit()
        self.db.refresh(self.campaign)

    def tearDown(self):
        self.db.close()

    def add_approved_generated_content(self):
        content = GeneratedContent(
            campaign_id=self.campaign.id,
            created_by=self.user.id,
            campaign_type="Awareness",
            topic="Community awareness update",
            channel="Email",
            prompt="test prompt",
            output="Hello [Name], here is your community update.",
            status="Approved",
        )
        self.db.add(content)
        self.db.commit()
        self.db.refresh(content)
        return content

    def test_preview_resolves_segment_members_and_approved_generated_content(self):
        content = self.add_approved_generated_content()

        preview = build_preview(self.db, self.campaign)

        self.assertEqual(preview["audience_total"], 5)
        self.assertEqual(preview["eligible"], 3)
        self.assertEqual(
            preview["skipped"],
            [{"reason": "No consent / opted out", "count": 2}],
        )
        self.assertEqual(len(preview["content"]), 1)
        self.assertEqual(
            preview["content"][0]["generated_content_id"], content.id
        )
        self.assertEqual(preview["content"][0]["text"], content.output)
        self.assertTrue(preview["can_send"])
        self.assertEqual(preview["by_channel"][0]["mode"], "mock")

    def test_missing_approved_content_keeps_audience_counts_and_blocks_send(self):
        preview = build_preview(self.db, self.campaign)

        self.assertEqual(preview["audience_total"], 5)
        self.assertEqual(preview["eligible"], 0)
        self.assertEqual(
            {item["reason"]: item["count"] for item in preview["skipped"]},
            {
                "No consent / opted out": 2,
                "No approved content for their language": 3,
            },
        )
        self.assertTrue(
            any("no approved content" in blocker.lower() for blocker in preview["blockers"])
        )
        self.assertFalse(preview["can_send"])
        with self.assertRaises(HTTPException):
            prepare_send(self.db, self.campaign)
        self.assertEqual(self.db.query(Message).count(), 0)

    def test_empty_audience_is_reported_as_empty_and_cannot_send(self):
        self.segment.filter_rules = {
            "logic": "AND",
            "rules": [
                {"field": "occupation", "operator": "equals", "value": "No matches"}
            ],
        }
        self.add_approved_generated_content()

        preview = build_preview(self.db, self.campaign)

        self.assertEqual(preview["audience_total"], 0)
        self.assertEqual(preview["eligible"], 0)
        self.assertTrue(
            any("No eligible recipients" in blocker for blocker in preview["blockers"])
        )
        self.assertFalse(preview["can_send"])

    def test_invalid_email_is_skipped_as_unreachable(self):
        self.members[0].email = "not-an-email"
        self.add_approved_generated_content()

        preview = build_preview(self.db, self.campaign)

        self.assertEqual(preview["audience_total"], 5)
        self.assertEqual(preview["eligible"], 2)
        self.assertEqual(
            {item["reason"]: item["count"] for item in preview["skipped"]},
            {
                "No consent / opted out": 2,
                "No email or phone for the campaign channels": 1,
            },
        )

    def test_disabled_mock_channel_blocks_without_creating_messages(self):
        self.add_approved_generated_content()
        setting = (
            self.db.query(ChannelSetting)
            .filter(ChannelSetting.channel == "Email")
            .one()
        )
        setting.enabled = False
        self.db.commit()

        preview = build_preview(self.db, self.campaign)

        self.assertEqual(preview["audience_total"], 5)
        self.assertEqual(preview["eligible"], 3)
        self.assertFalse(preview["can_send"])
        self.assertTrue(any("Email is switched off" in item for item in preview["blockers"]))
        with self.assertRaises(HTTPException):
            prepare_send(self.db, self.campaign)
        self.assertEqual(self.db.query(Message).count(), 0)

    def test_approving_generated_content_creates_campaign_content_record(self):
        content = self.add_approved_generated_content()
        content.status = "In Review"
        self.db.add(
            ContentReview(
                content_id=content.id,
                reviewed_by=self.user.id,
                overall_score=95,
                reviewed_text=content.output,
                issues=[],
                suggestions=[],
            )
        )
        self.db.commit()

        result = approve_content(
            content.id,
            ApprovalRequest(comment=None),
            self.db,
            self.user,
        )

        stored = (
            self.db.query(CampaignContent)
            .filter(
                CampaignContent.campaign_id == self.campaign.id,
                CampaignContent.generated_content_id == content.id,
                CampaignContent.status == "Approved",
            )
            .one()
        )
        self.assertEqual(result["status"], "Approved")
        self.assertEqual(stored.channel, "Email")
        self.assertEqual(stored.text, content.output)

        preview = build_preview(self.db, self.campaign)

        self.assertTrue(preview["can_send"])
        self.assertEqual(len(preview["content"]), 1)
        self.assertEqual(
            preview["content"][0]["generated_content_id"], content.id
        )

    def test_legacy_approved_generation_is_linked_before_delivery(self):
        generated = self.add_approved_generated_content()
        fallback = next(
            item
            for item in _approved_contents(self.db, self.campaign)
            if item.id is None
        )

        content_id = _ensure_campaign_content(
            self.db,
            self.campaign,
            fallback,
            {},
        )
        stored = self.db.get(CampaignContent, content_id)

        self.assertIsNotNone(content_id)
        self.assertEqual(stored.generated_content_id, generated.id)
        self.assertEqual(stored.status, "Approved")
        self.assertEqual(stored.text, generated.output)


if __name__ == "__main__":
    unittest.main()
