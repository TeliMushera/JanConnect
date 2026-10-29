"""Add AI content generation, translation, review, and approval records.

Revision ID: 91f27b6b0c2a
Revises: dbbce438e15d
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "91f27b6b0c2a"
down_revision: Union[str, Sequence[str], None] = "dbbce438e15d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "generated_contents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("campaign_id", sa.Integer(), sa.ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("campaign_type", sa.String(length=60), nullable=False),
        sa.Column("topic", sa.Text(), nullable=False),
        sa.Column("channel", sa.String(length=30), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("output", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="Draft"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_generated_contents_id", "generated_contents", ["id"])

    op.create_table(
        "content_translations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("campaign_id", sa.Integer(), sa.ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=True),
        sa.Column("message_id", sa.Integer(), sa.ForeignKey("messages.id", ondelete="CASCADE"), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("translated_text", sa.Text(), nullable=False),
        sa.Column("source_hash", sa.String(length=64), nullable=False),
        sa.Column("source_language", sa.String(length=40), nullable=False, server_default="English"),
        sa.Column("target_language", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="Auto-translated"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_content_translations_id", "content_translations", ["id"])
    op.create_index(
        "ix_translation_cache_key",
        "content_translations",
        ["created_by", "source_hash", "target_language"],
    )

    op.create_table(
        "content_variants",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("campaign_id", sa.Integer(), sa.ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("segment", sa.String(length=120), nullable=False),
        sa.Column("language", sa.String(length=40), nullable=False, server_default="English"),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_content_variants_id", "content_variants", ["id"])

    op.create_table(
        "tone_analyses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("content_id", sa.Integer(), sa.ForeignKey("generated_contents.id", ondelete="CASCADE"), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("detected_tone", sa.String(length=30), nullable=False),
        sa.Column("sentiment_score", sa.Float(), nullable=False),
        sa.Column("readability_level", sa.String(length=40), nullable=False),
        sa.Column("clarity_score", sa.Float(), nullable=False),
        sa.Column("suggestions", sa.JSON(), nullable=False),
        sa.Column("improved_text", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_tone_analyses_id", "tone_analyses", ["id"])

    op.create_table(
        "compliance_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("rule_type", sa.String(length=30), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("channel", sa.String(length=30), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_compliance_rules_id", "compliance_rules", ["id"])

    op.create_table(
        "campaign_contents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("campaign_id", sa.Integer(), sa.ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False),
        sa.Column("generated_content_id", sa.Integer(), sa.ForeignKey("generated_contents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("language", sa.String(length=40), nullable=False, server_default="English"),
        sa.Column("segment", sa.String(length=120), nullable=False, server_default="All"),
        sa.Column("channel", sa.String(length=30), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="Draft"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_campaign_contents_id", "campaign_contents", ["id"])

    op.create_table(
        "approval_audits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("content_id", sa.Integer(), sa.ForeignKey("generated_contents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("campaign_content_id", sa.Integer(), sa.ForeignKey("campaign_contents.id", ondelete="CASCADE"), nullable=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_approval_audits_id", "approval_audits", ["id"])

    op.create_table(
        "content_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("content_id", sa.Integer(), sa.ForeignKey("generated_contents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("campaign_content_id", sa.Integer(), sa.ForeignKey("campaign_contents.id", ondelete="CASCADE"), nullable=True),
        sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("overall_score", sa.Integer(), nullable=False),
        sa.Column("reviewed_text", sa.Text(), nullable=False),
        sa.Column("issues", sa.JSON(), nullable=False),
        sa.Column("suggestions", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_content_reviews_id", "content_reviews", ["id"])


def downgrade() -> None:
    op.drop_index("ix_content_reviews_id", table_name="content_reviews")
    op.drop_table("content_reviews")
    op.drop_index("ix_approval_audits_id", table_name="approval_audits")
    op.drop_table("approval_audits")
    op.drop_index("ix_campaign_contents_id", table_name="campaign_contents")
    op.drop_table("campaign_contents")
    op.drop_index("ix_compliance_rules_id", table_name="compliance_rules")
    op.drop_table("compliance_rules")
    op.drop_index("ix_tone_analyses_id", table_name="tone_analyses")
    op.drop_table("tone_analyses")
    op.drop_index("ix_content_variants_id", table_name="content_variants")
    op.drop_table("content_variants")
    op.drop_index("ix_translation_cache_key", table_name="content_translations")
    op.drop_index("ix_content_translations_id", table_name="content_translations")
    op.drop_table("content_translations")
    op.drop_index("ix_generated_contents_id", table_name="generated_contents")
    op.drop_table("generated_contents")
