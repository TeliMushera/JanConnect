import argparse

from app.database import SessionLocal
from app.models.audience_member import AudienceMember
from app.models.audience_segment import AudienceSegment
from app.models.campaign import Campaign
from app.models.channel_setting import ChannelSetting
from app.models.segment import Segment
from app.models.template import Template
from app.models.user import User
from app.routers.auth import seed_default_roles


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create safe, repeatable demo audience, segment, template, and campaign data."
    )
    parser.add_argument("--email", required=True, help="Registered account that owns demo records")
    args = parser.parse_args()

    with SessionLocal() as db:
        seed_default_roles(db)
        user = db.query(User).filter(User.email == args.email.strip().lower()).first()
        if user is None:
            parser.error("Register this account in the app before seeding demo data.")

        members = []
        samples = [
            {
                "name": "Asha Demo",
                "email": "asha.demo@example.test",
                "phone": "+919876540001",
                "city": "Mysuru",
                "preferred_language": "English",
                "preferred_channel": "Email",
            },
            {
                "name": "Ravi Demo",
                "email": "ravi.demo@example.test",
                "phone": "+919876540002",
                "city": "Bengaluru",
                "preferred_language": "Kannada",
                "preferred_channel": "SMS",
            },
        ]
        for sample in samples:
            member = (
                db.query(AudienceMember)
                .filter(AudienceMember.email == sample["email"])
                .first()
            )
            if member is None:
                member = AudienceMember(
                    **sample,
                    consent_status=True,
                    state="Karnataka",
                    age=30,
                )
                db.add(member)
                db.flush()
            members.append(member)

        segment = db.query(Segment).filter(Segment.name == "JanConnect Demo Residents").first()
        if segment is None:
            segment = Segment(
                name="JanConnect Demo Residents",
                description="Example audience created by the local demo seeder.",
                filter_rules={},
            )
            db.add(segment)
            db.flush()
        for member in members:
            if db.get(AudienceSegment, (member.id, segment.id)) is None:
                db.add(AudienceSegment(audience_member_id=member.id, segment_id=segment.id))

        template = (
            db.query(Template)
            .filter(
                Template.name == "Demo Community Health Notice",
                Template.created_by == user.id,
            )
            .first()
        )
        if template is None:
            db.add(
                Template(
                    name="Demo Community Health Notice",
                    template_type="Email",
                    category="Public Health",
                    language="English",
                    content="Hello {name}, a free health camp is happening in {area}.",
                    tags=["demo", "health"],
                    created_by=user.id,
                )
            )

        campaign = (
            db.query(Campaign)
            .filter(
                Campaign.title == "Demo Community Health Update",
                Campaign.created_by == user.id,
            )
            .first()
        )
        if campaign is None:
            campaign = Campaign(
                title="Demo Community Health Update",
                description="A draft campaign for safely testing the local workflow.",
                campaign_type="Awareness",
                objective="Share a health camp announcement.",
                target_segments=[segment.id],
                channels=["Email", "SMS"],
                created_by=user.id,
                status="Draft",
            )
            db.add(campaign)

        email_channel = (
            db.query(ChannelSetting)
            .filter(ChannelSetting.channel == "Email")
            .first()
        )
        if email_channel is None:
            db.add(
                ChannelSetting(
                    channel="Email",
                    enabled=True,
                    mode="mock",
                    config={},
                    updated_by=user.id,
                )
            )

        db.commit()
        print(
            "Demo data is ready: 2 example recipients, "
            f"segment '{segment.name}', a reusable template, and a draft campaign."
        )
        print("Example addresses use the reserved .test domain; Mock mode does not email them.")


if __name__ == "__main__":
    main()
