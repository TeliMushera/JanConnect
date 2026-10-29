import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.ai_content import (
    ApprovalAudit,
    CampaignContent,
    ComplianceRule,
    ContentReview,
    ContentTranslation,
    GeneratedContent,
)
from app.models.campaign import Campaign
from app.models.role import Role
from app.models.user import User
from app.routers.ai import (
    _make_translation,
    _sms_length_limit,
    analyze_tone,
    approve_campaign_content,
    approve_content,
    archive_generation,
    create_campaign_content_revision,
    create_content_revision,
    fix_review_issues,
    generate,
    generation_history,
    personalize,
    review,
    run_content_pipeline,
    submit_for_review,
    submit_campaign_content,
    translate_bulk,
    update_history_title,
)
from app.services.prompts import build_generation_prompt
from app.schemas.ai import (
    ApprovalRequest,
    BulkTranslateRequest,
    GenerateRequest,
    HistoryTitleUpdate,
    PersonalizeRequest,
    PipelineRequest,
    ReviewRequest,
    ReviewFixRequest,
    ToneRequest,
)


class AIWorkflowTests(unittest.TestCase):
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

    def tearDown(self):
        self.db.close()

    def test_generation_saves_prompt_output_and_sms_length(self):
        request = GenerateRequest(
            campaign_type="awareness",
            topic="Polio camp this Sunday",
            audience="Families",
            tone="friendly",
            length="SMS short",
            channel="SMS",
            key_points=["Sunday", "Bring your family"],
        )
        with patch("app.routers.ai.generate_text", return_value="A" * 220):
            response = generate(request, self.db, self.user)

        saved = self.db.query(GeneratedContent).one()
        self.assertEqual(response["id"], saved.id)
        self.assertEqual(saved.output, response["message"])
        self.assertLessEqual(response["character_count"], 160)
        self.assertTrue(response["sms_shortened"])
        self.assertNotIn("...", response["message"])
        self.assertIn("Polio camp this Sunday", saved.prompt)
        self.assertIn("both personalization placeholders [Name] and [City]", saved.prompt)
        self.assertIn("[Name]", saved.output)
        self.assertIn("[City]", saved.output)

    def test_sms_truncation_ends_at_a_word_without_ellipsis(self):
        message = "Hello [Name] from [City]. " + "community " * 30

        shortened = _sms_length_limit(message, "SMS")

        self.assertLessEqual(len(shortened), 160)
        self.assertTrue(shortened.endswith("community"))
        self.assertNotIn("...", shortened)

    def test_email_channel_uses_long_format_without_a_manual_length_choice(self):
        prompt = build_generation_prompt(
            campaign_type="awareness",
            topic="School enrollment",
            audience="Families",
            tone="friendly",
            length="SMS short",
            channel="Email",
            key_points=[],
        )

        self.assertIn("approximately 150 to 250 words", prompt)

    def test_review_fix_returns_complete_sms_not_review_instructions(self):
        request = ReviewFixRequest(
            text="Hello [Name] from [City]. Join the health camp.",
            channel="SMS",
            issues=[
                "Add a contact number. Suggested correction: Replace instruction with a phone number."
            ],
        )
        fixed = "Hello [Name] from [City]. Join us Sunday. Call 1234567890."
        with patch("app.routers.ai.generate_text", return_value=fixed) as llm:
            result = fix_review_issues(request, self.user)

        self.assertEqual(result["message"], fixed)
        self.assertLessEqual(result["character_count"], 160)
        prompt = llm.call_args.args[0]
        self.assertIn("Never return editing directions", prompt)
        self.assertIn("Strict maximum length: 160 characters", prompt)

    def test_review_fix_rejects_sms_rewrite_over_character_limit(self):
        request = ReviewFixRequest(
            text="Short SMS",
            channel="SMS",
            issues=["Clarify the details."],
        )
        with patch("app.routers.ai.generate_text", return_value="X" * 161):
            with self.assertRaises(HTTPException) as error:
                fix_review_issues(request, self.user)

        self.assertEqual(error.exception.status_code, 422)
        self.assertIn("160-character SMS limit", error.exception.detail)

    def test_review_fix_rejects_instruction_text_instead_of_message_copy(self):
        request = ReviewFixRequest(
            text="Dear [Name], visit the health camp.",
            channel="WhatsApp",
            issues=["Add a specific date and time."],
        )
        instructions = (
            "Dear [Name], Replace the instruction with an actual phone number "
            "or URL. Include the specific date. State the time clearly."
        )
        with patch("app.routers.ai.generate_text", return_value=instructions):
            with self.assertRaises(HTTPException) as error:
                fix_review_issues(request, self.user)

        self.assertEqual(error.exception.status_code, 502)
        self.assertIn("editing instructions", error.exception.detail)

    def test_regenerating_same_title_updates_its_history_item(self):
        request = GenerateRequest(
            campaign_type="awareness",
            topic="Polio camp",
            audience="Families",
            tone="friendly",
            channel="WhatsApp",
        )
        with patch(
            "app.routers.ai.generate_text",
            side_effect=[
                "First draft.",
                "Updated draft.",
            ],
        ):
            first = generate(request, self.db, self.user)
            second = generate(request, self.db, self.user)

        self.assertEqual(first["id"], second["id"])
        self.assertEqual(second["message"], "Hello [Name] from [City]. Updated draft.")
        self.assertEqual(self.db.query(GeneratedContent).count(), 1)
        self.assertEqual(len(generation_history(30, self.db, self.user)), 1)

    def test_generation_history_returns_all_owned_records_across_campaigns(self):
        campaign = Campaign(
            title="Health camp",
            campaign_type="Awareness",
            created_by=self.user.id,
            target_segments=[],
            channels=["SMS"],
        )
        self.db.add(campaign)
        self.db.flush()
        own_campaign_content = GeneratedContent(
            campaign_id=campaign.id,
            created_by=self.user.id,
            campaign_type="awareness",
            topic="Own campaign message",
            channel="SMS",
            prompt="Prompt",
            output="Own campaign output",
        )
        own_unlinked_content = GeneratedContent(
            created_by=self.user.id,
            campaign_type="awareness",
            topic="Unlinked message",
            channel="SMS",
            prompt="Prompt",
            output="Unlinked output",
        )
        duplicate_title_content = GeneratedContent(
            campaign_id=campaign.id,
            created_by=self.user.id,
            campaign_type="awareness",
            topic=" Own   campaign message ",
            channel="WhatsApp",
            prompt="Prompt",
            output="Latest version",
        )
        another_user = User(
            name="Other Manager",
            email="other-manager@example.test",
            organization_name="Test Org",
            password_hash="not-a-real-password-hash",
            role_id=self.user.role_id,
        )
        self.db.add(another_user)
        self.db.flush()
        another_user_content = GeneratedContent(
            campaign_id=campaign.id,
            created_by=another_user.id,
            campaign_type="awareness",
            topic="Other user's message",
            channel="SMS",
            prompt="Prompt",
            output="Other output",
        )
        self.db.add_all(
            [
                own_campaign_content,
                own_unlinked_content,
                duplicate_title_content,
                another_user_content,
            ]
        )
        self.db.commit()

        records = generation_history(30, self.db, self.user)

        self.assertEqual({item["topic"] for item in records}, {
            "Own campaign message",
            "Unlinked message",
        })

    def test_archiving_generation_hides_it_without_deleting_campaign_content(self):
        campaign = Campaign(
            title="Health camp",
            campaign_type="Awareness",
            created_by=self.user.id,
            target_segments=[],
            channels=["SMS"],
        )
        self.db.add(campaign)
        self.db.flush()
        generated = GeneratedContent(
            campaign_id=campaign.id,
            created_by=self.user.id,
            campaign_type="awareness",
            topic="Campaign message",
            channel="SMS",
            prompt="Prompt",
            output="Message",
        )
        self.db.add(generated)
        self.db.flush()
        campaign_content = CampaignContent(
            campaign_id=campaign.id,
            generated_content_id=generated.id,
            created_by=self.user.id,
            language="English",
            segment="All",
            channel="SMS",
            text="Message",
        )
        self.db.add(campaign_content)
        self.db.commit()

        result = archive_generation(generated.id, self.db, self.user)

        self.assertEqual(result.status_code, 204)
        self.assertEqual(generation_history(30, self.db, self.user), [])
        self.assertIsNotNone(
            self.db.query(CampaignContent).filter_by(id=campaign_content.id).first()
        )
        self.assertTrue(
            self.db.query(GeneratedContent).filter_by(id=generated.id).one().is_archived
        )

    def test_cannot_archive_another_users_generation(self):
        other_user = User(
            name="Other Manager",
            email="other-manager@example.test",
            organization_name="Test Org",
            password_hash="not-a-real-password-hash",
            role_id=self.user.role_id,
        )
        self.db.add(other_user)
        self.db.flush()
        generated = GeneratedContent(
            created_by=other_user.id,
            campaign_type="awareness",
            topic="Private message",
            channel="SMS",
            prompt="Prompt",
            output="Message",
        )
        self.db.add(generated)
        self.db.commit()

        with self.assertRaises(HTTPException) as error:
            archive_generation(generated.id, self.db, self.user)

        self.assertEqual(error.exception.status_code, 403)

    def test_bulk_translation_preserves_placeholders_and_reuses_cache(self):
        request = BulkTranslateRequest(
            text="Hello {name}, camp on 2026-11-02. Call 1234567890.",
            target_languages=["Gujarati"],
        )
        translated = "નમસ્તે ZXQPH0000QXZ ZXQPH0001QXZ ZXQPH0002QXZ"
        with patch("app.routers.ai.generate_text", return_value=translated) as llm:
            first = translate_bulk(request, self.db, self.user)
            second = translate_bulk(request, self.db, self.user)

        self.assertIn("{name}", first["translations"][0]["text"])
        self.assertIn("2026-11-02", first["translations"][0]["text"])
        self.assertIn("1234567890", first["translations"][0]["text"])
        self.assertEqual(first["translations"][0]["text"], second["translations"][0]["text"])
        self.assertEqual(llm.call_count, 1)
        self.assertEqual(self.db.query(ContentTranslation).count(), 2)

    def test_placeholder_personalization_fills_profile_fields(self):
        request = PersonalizeRequest(
            base_message="Hello [Name], visit us in [City].",
            recipient={"name": "Asha", "city": "Mysuru"},
        )
        response = personalize(request, self.user)
        self.assertEqual(response["message"], "Hello Asha, visit us in Mysuru.")

    def test_history_title_can_be_edited_without_creating_another_record(self):
        generated = GeneratedContent(
            created_by=self.user.id,
            campaign_type="awareness",
            topic="Old title",
            channel="SMS",
            prompt="Prompt",
            output="Current message",
        )
        self.db.add(generated)
        self.db.commit()

        result = update_history_title(
            generated.id,
            HistoryTitleUpdate(title="Updated title"),
            self.db,
            self.user,
        )

        self.assertEqual(result["title"], "Updated title")
        self.assertEqual(self.db.query(GeneratedContent).count(), 1)

    def test_revision_of_approved_content_creates_editable_draft(self):
        approved = GeneratedContent(
            created_by=self.user.id,
            campaign_type="awareness",
            topic="Health camp",
            channel="WhatsApp",
            prompt="Prompt",
            output="Approved original",
            status="Approved",
        )
        self.db.add(approved)
        self.db.commit()
        self.db.refresh(approved)

        revision = create_content_revision(approved.id, self.db, self.user)

        self.assertNotEqual(revision["id"], approved.id)
        self.assertEqual(revision["message"], "Approved original")
        self.assertEqual(revision["status"], "Draft")
        self.assertEqual(
            self.db.query(GeneratedContent).filter_by(id=approved.id).one().status,
            "Approved",
        )

    def test_campaign_content_revision_preserves_approved_copy(self):
        campaign = Campaign(
            title="Health camp",
            campaign_type="Awareness",
            created_by=self.user.id,
            target_segments=[],
            channels=["SMS"],
        )
        approved = GeneratedContent(
            created_by=self.user.id,
            campaign_type="awareness",
            topic="Health camp",
            channel="SMS",
            prompt="Test prompt",
            output="Approved source message.",
            status="Approved",
        )
        self.db.add_all([campaign, approved])
        self.db.commit()
        source = CampaignContent(
            campaign_id=campaign.id,
            generated_content_id=approved.id,
            created_by=self.user.id,
            language="English",
            segment="All",
            channel="SMS",
            text="Approved source message.",
            status="Approved",
        )
        self.db.add(source)
        self.db.commit()
        self.db.refresh(source)

        revision = create_campaign_content_revision(source.id, self.db, self.user)

        self.assertNotEqual(revision["id"], source.id)
        self.assertNotEqual(revision["generated_content_id"], approved.id)
        self.assertEqual(revision["status"], "Draft")
        self.assertEqual(
            self.db.query(CampaignContent).filter_by(id=source.id).one().status,
            "Approved",
        )
        self.assertEqual(
            self.db.query(GeneratedContent).filter_by(id=approved.id).one().output,
            "Approved source message.",
        )

    def test_tone_analysis_reports_expected_tone_mismatch(self):
        request = ToneRequest(
            text="Please stay calm.",
            campaign_type="emergency alert",
            channel="SMS",
        )
        llm_result = json.dumps(
            {
                "detected_tone": "friendly",
                "sentiment_score": 0.4,
                "readability_level": "simple",
                "clarity_score": 85,
                "suggestions": [],
            }
        )
        with patch("app.routers.ai.generate_text", return_value=llm_result):
            result = analyze_tone(request, self.db, self.user)
        self.assertFalse(result["tone_matches_expectation"])
        self.assertTrue(any("too casual" in item for item in result["suggestions"]))

    def test_review_blocks_approval_for_critical_compliance_issue(self):
        self.db.add(
            ComplianceRule(
                created_by=self.user.id,
                name="Required helpline",
                rule_type="mandatory_phrase",
                value="Call 112",
                is_active=True,
            )
        )
        self.db.commit()
        llm_result = json.dumps(
            {"overall_score": 95, "issues": [], "suggestions": []}
        )
        with patch("app.routers.ai.generate_text", return_value=llm_result):
            result = review(
                ReviewRequest(text="Visit the health camp.", channel="WhatsApp"),
                self.db,
                self.user,
            )

        self.assertFalse(result["can_approve"])
        self.assertTrue(any(issue["critical"] for issue in result["issues"]))
        with self.assertRaises(HTTPException) as submit_error:
            submit_for_review(result["content_id"], self.db, self.user)
        self.assertEqual(submit_error.exception.status_code, 409)
        with self.assertRaises(HTTPException) as error:
            approve_content(
                result["content_id"],
                ApprovalRequest(comment="Please fix the missing number."),
                self.db,
                self.user,
            )
        self.assertEqual(error.exception.status_code, 409)

    def test_primary_content_submit_does_not_duplicate_audit(self):
        llm_result = json.dumps(
            {"overall_score": 98, "issues": [], "suggestions": []}
        )
        with patch("app.routers.ai.generate_text", return_value=llm_result):
            reviewed = review(
                ReviewRequest(text="Visit the health camp.", channel="SMS"),
                self.db,
                self.user,
            )

        first = submit_for_review(reviewed["content_id"], self.db, self.user)
        second = submit_for_review(reviewed["content_id"], self.db, self.user)

        self.assertEqual(first["status"], "In Review")
        self.assertEqual(second["status"], "In Review")
        audit = self.db.query(ApprovalAudit).filter(
            ApprovalAudit.content_id == reviewed["content_id"],
            ApprovalAudit.campaign_content_id.is_(None),
            ApprovalAudit.action == "Submitted",
        ).all()
        self.assertEqual(len(audit), 1)

    def test_campaign_message_requires_review_and_submission_before_approval(self):
        campaign = Campaign(
            title="Health camp",
            campaign_type="Awareness",
            created_by=self.user.id,
            target_segments=[],
            channels=["SMS"],
        )
        generated = GeneratedContent(
            created_by=self.user.id,
            campaign_type="awareness",
            topic="Health camp",
            channel="SMS",
            prompt="Test prompt",
            output="Visit the health camp.",
        )
        self.db.add_all([campaign, generated])
        self.db.commit()
        content = CampaignContent(
            campaign_id=campaign.id,
            generated_content_id=generated.id,
            created_by=self.user.id,
            language="Hindi",
            segment="Parents",
            channel="SMS",
            text="Visit the health camp.",
        )
        self.db.add(content)
        self.db.commit()
        self.db.refresh(content)

        with self.assertRaises(HTTPException) as error:
            approve_campaign_content(
                content.id, ApprovalRequest(), self.db, self.user
            )
        self.assertEqual(error.exception.status_code, 409)

        llm_result = json.dumps(
            {"overall_score": 98, "issues": [], "suggestions": []}
        )
        with patch("app.routers.ai.generate_text", return_value=llm_result):
            review(
                ReviewRequest(
                    text=content.text,
                    channel="SMS",
                    campaign_id=campaign.id,
                    content_id=generated.id,
                    campaign_content_id=content.id,
                ),
                self.db,
                self.user,
            )
        submit_campaign_content(content.id, self.db, self.user)
        result = approve_campaign_content(
            content.id,
            ApprovalRequest(comment="Approved after review."),
            self.db,
            self.user,
        )

        self.assertEqual(result["status"], "Approved")
        audit = self.db.query(ApprovalAudit).filter(
            ApprovalAudit.campaign_content_id == content.id
        ).all()
        self.assertEqual({item.action for item in audit}, {"Submitted", "Approved"})

    def test_campaign_content_submit_does_not_duplicate_audit(self):
        campaign = Campaign(
            title="Health camp",
            campaign_type="Awareness",
            created_by=self.user.id,
            target_segments=[],
            channels=["SMS"],
        )
        generated = GeneratedContent(
            created_by=self.user.id,
            campaign_type="awareness",
            topic="Health camp",
            channel="SMS",
            prompt="Test prompt",
            output="Visit the health camp.",
        )
        self.db.add_all([campaign, generated])
        self.db.commit()
        content = CampaignContent(
            campaign_id=campaign.id,
            generated_content_id=generated.id,
            created_by=self.user.id,
            language="English",
            segment="All",
            channel="SMS",
            text="Visit the health camp.",
        )
        self.db.add(content)
        self.db.commit()
        self.db.refresh(content)
        llm_result = json.dumps(
            {"overall_score": 98, "issues": [], "suggestions": []}
        )
        with patch("app.routers.ai.generate_text", return_value=llm_result):
            review(
                ReviewRequest(
                    text=content.text,
                    channel="SMS",
                    campaign_id=campaign.id,
                    content_id=generated.id,
                    campaign_content_id=content.id,
                ),
                self.db,
                self.user,
            )

        first = submit_campaign_content(content.id, self.db, self.user)
        second = submit_campaign_content(content.id, self.db, self.user)

        self.assertEqual(first["status"], "In Review")
        self.assertEqual(second["status"], "In Review")
        audit = self.db.query(ApprovalAudit).filter(
            ApprovalAudit.campaign_content_id == content.id,
            ApprovalAudit.action == "Submitted",
        ).all()
        self.assertEqual(len(audit), 1)

    def test_pipeline_persists_campaign_content_and_review(self):
        campaign = Campaign(
            title="Polio awareness",
            campaign_type="Awareness",
            created_by=self.user.id,
            target_segments=[],
            channels=["SMS"],
        )
        self.db.add(campaign)
        self.db.commit()
        self.db.refresh(campaign)
        llm_responses = [
            "Polio camp this Sunday. Bring your family.",
            json.dumps(
                {
                    "detected_tone": "friendly",
                    "sentiment_score": 0.6,
                    "readability_level": "simple",
                    "clarity_score": 90,
                    "suggestions": [],
                }
            ),
            json.dumps({"overall_score": 95, "issues": [], "suggestions": []}),
        ] * 2
        request = PipelineRequest(
            campaign_type="awareness",
            topic="Polio camp this Sunday",
            audience="Families",
            tone="friendly",
            channel="SMS",
        )
        with patch("app.routers.ai.generate_text", side_effect=llm_responses):
            result = run_content_pipeline(
                campaign.id, request, self.db, self.user
            )
            run_content_pipeline(campaign.id, request, self.db, self.user)

        self.assertEqual(result["status"], "Draft")
        self.assertEqual(self.db.query(CampaignContent).count(), 1)
        self.assertEqual(self.db.query(ContentReview).count(), 2)
        self.assertEqual(self.db.query(GeneratedContent).count(), 1)

    def test_translation_cache_helper_skips_provider_on_repeat(self):
        with patch(
            "app.routers.ai.generate_text",
            return_value="ZXQPH0000QXZ ZXQPH0001QXZ",
        ) as llm:
            _make_translation(
                self.db,
                text="{name} 123",
                source_language="English",
                target_language="Hindi",
                user=self.user,
            )
            _make_translation(
                self.db,
                text="{name} 123",
                source_language="English",
                target_language="Hindi",
                user=self.user,
            )
        self.assertEqual(llm.call_count, 1)


if __name__ == "__main__":
    unittest.main()
