import unittest
from datetime import datetime

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.campaign import Campaign
from app.models.role import Role
from app.models.segment import Segment
from app.models.template import Template
from app.models.user import User
from app.routers.campaigns import (
    change_campaign_status,
    clone_campaign,
    create_campaign,
    update_campaign,
)
from app.routers.templates import list_templates, preview_template
from app.schemas.campaign import CampaignCreate, CampaignUpdate
from app.schemas.template import TemplateCreate


class CampaignWorkflowTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(engine)
        self.session_factory = sessionmaker(bind=engine)
        self.db = self.session_factory()
        role = Role(name="Campaign Manager", description="Test role")
        self.db.add(role)
        self.db.flush()
        self.user = User(
            name="Test Manager",
            email="manager@example.test",
            organization_name="Test Org",
            password_hash="not-a-real-password-hash",
            role_id=role.id,
        )
        self.segment = Segment(name="Families", filter_rules={})
        self.db.add_all([self.user, self.segment])
        self.db.commit()
        self.db.refresh(self.user)
        self.db.refresh(self.segment)

    def tearDown(self):
        self.db.close()

    def test_create_campaign_forces_emergency_priority(self):
        request = CampaignCreate(
            title="Safety update",
            campaign_type="Emergency Alert",
            priority="Low",
            created_by=self.user.id,
        )

        campaign = create_campaign(request, self.db, self.user)

        self.assertEqual(campaign.priority, "High")
        self.assertEqual(campaign.status, "Draft")

    def test_create_campaign_accepts_selected_priority_and_segments(self):
        request = CampaignCreate(
            title="Community update",
            campaign_type="Awareness",
            priority="Low",
            created_by=self.user.id,
            target_segments=[self.segment.id],
        )

        campaign = create_campaign(request, self.db, self.user)

        self.assertEqual(campaign.priority, "Low")
        self.assertEqual(campaign.target_segments, [self.segment.id])

    def test_update_campaign_preserves_status_and_allows_priority_change(self):
        campaign = Campaign(
            title="Scheduled update",
            campaign_type="Awareness",
            created_by=self.user.id,
            priority="Normal",
            status="Scheduled",
        )
        self.db.add(campaign)
        self.db.commit()
        self.db.refresh(campaign)

        updated = update_campaign(
            campaign.id,
            CampaignUpdate(priority="Low"),
            self.db,
        )

        self.assertEqual(updated.status, "Scheduled")
        self.assertEqual(updated.priority, "Low")

    def test_update_emergency_campaign_forces_high_priority(self):
        campaign = Campaign(
            title="Safety update",
            campaign_type="Awareness",
            created_by=self.user.id,
        )
        self.db.add(campaign)
        self.db.commit()
        self.db.refresh(campaign)

        updated = update_campaign(
            campaign.id,
            CampaignUpdate(campaign_type="Emergency Alert", priority="Low"),
            self.db,
        )

        self.assertEqual(updated.priority, "High")

    def test_update_campaign_rejects_unknown_segment(self):
        campaign = Campaign(
            title="Community update",
            campaign_type="Awareness",
            created_by=self.user.id,
        )
        self.db.add(campaign)
        self.db.commit()
        self.db.refresh(campaign)

        with self.assertRaises(HTTPException) as raised:
            update_campaign(
                campaign.id,
                CampaignUpdate(target_segments=[999]),
                self.db,
            )

        self.assertEqual(raised.exception.status_code, 400)

    def test_campaign_schema_rejects_invalid_values_and_date_order(self):
        with self.assertRaises(ValidationError):
            CampaignCreate(
                title="Invalid type",
                campaign_type="Other",
                created_by=self.user.id,
            )

        with self.assertRaises(ValidationError):
            CampaignCreate(
                title="Invalid dates",
                campaign_type="Awareness",
                created_by=self.user.id,
                start_date=datetime(2026, 10, 2),
                end_date=datetime(2026, 10, 1),
            )

        with self.assertRaises(ValidationError):
            CampaignUpdate(status="Unknown")

    def test_clone_campaign_creates_a_draft_copy(self):
        original = Campaign(
            title="Community update",
            campaign_type="Awareness",
            created_by=self.user.id,
            priority="High",
            status="Approved",
        )
        self.db.add(original)
        self.db.commit()
        self.db.refresh(original)

        cloned = clone_campaign(original.id, self.db, self.user)

        self.assertEqual(cloned.title, "Community update (Copy)")
        self.assertEqual(cloned.status, "Draft")
        self.assertEqual(cloned.priority, original.priority)

    def test_clone_emergency_campaign_keeps_high_priority(self):
        original = Campaign(
            title="Safety update",
            campaign_type="Emergency Alert",
            created_by=self.user.id,
            priority="Low",
            status="Approved",
        )
        self.db.add(original)
        self.db.commit()
        self.db.refresh(original)

        cloned = clone_campaign(original.id, self.db, self.user)

        self.assertEqual(cloned.priority, "High")


class TemplateWorkflowTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(engine)
        self.session_factory = sessionmaker(bind=engine)
        self.db = self.session_factory()
        role = Role(name="Campaign Manager", description="Test role")
        self.db.add(role)
        self.db.flush()
        self.user = User(
            name="Test Manager",
            email="manager@example.test",
            organization_name="Test Org",
            password_hash="not-a-real-password-hash",
            role_id=role.id,
        )
        self.db.add(self.user)
        self.db.commit()
        self.db.refresh(self.user)
        self.template = Template(
            name="Community message",
            template_type="Awareness",
            content="Hello {name}, an event is in {area}.",
            category="General",
            tags=["health", "outreach"],
            language="English",
            created_by=self.user.id,
        )
        self.db.add(self.template)
        self.db.commit()
        self.db.refresh(self.template)

    def tearDown(self):
        self.db.close()

    def test_template_search_includes_tags(self):
        templates = list_templates(
            search="outreach",
            category=None,
            language=None,
            db=self.db,
        )

        self.assertEqual([template.id for template in templates], [self.template.id])

    def test_template_preview_fills_placeholders_case_insensitively(self):
        response = preview_template(
            self.template.id,
            {"NAME": "Ananya", "area": "Bengaluru"},
            self.db,
        )

        self.assertEqual(
            response["preview"],
            "Hello Ananya, an event is in Bengaluru.",
        )
        self.assertEqual(response["unfilled_placeholders"], [])

    def test_template_create_uses_independent_tag_defaults(self):
        first = TemplateCreate(
            name="First",
            content="First message",
            created_by=self.user.id,
        )
        second = TemplateCreate(
            name="Second",
            content="Second message",
            created_by=self.user.id,
        )

        first.tags.append("health")

        self.assertEqual(second.tags, [])


if __name__ == "__main__":
    unittest.main()
