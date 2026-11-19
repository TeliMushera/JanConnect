from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.automation_rule import AutomationRule
from app.models.campaign import Campaign
from app.models.ai_content import CampaignContent, GeneratedContent
from app.models.user import User
from app.routers.auth import require_role

router = APIRouter(tags=["Campaign automation"])
automation_roles = require_role("Admin", "Campaign Manager")


class AutomationRuleCreate(BaseModel):
    source_channel: Literal["Email", "SMS", "WhatsApp"]
    fallback_channel: Literal["Email", "SMS"]
    unopened_hours: int = Field(default=24, ge=1, le=168)
    enabled: bool = True

    @model_validator(mode="after")
    def require_different_channels(self):
        if self.source_channel == self.fallback_channel:
            raise ValueError("The follow-up channel must differ from the original channel.")
        return self


class AutomationRuleEnabled(BaseModel):
    enabled: bool


def _rule_dict(rule: AutomationRule) -> dict:
    return {
        "id": rule.id,
        "campaign_id": rule.campaign_id,
        "source_channel": rule.source_channel,
        "fallback_channel": rule.fallback_channel,
        "unopened_hours": rule.unopened_hours,
        "enabled": rule.enabled,
        "created_at": rule.created_at,
    }


@router.get("/campaigns/{campaign_id}/automation-rules")
def list_automation_rules(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(automation_roles),
):
    if db.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    rules = (
        db.query(AutomationRule)
        .filter(AutomationRule.campaign_id == campaign_id)
        .order_by(AutomationRule.id)
        .all()
    )
    return [_rule_dict(rule) for rule in rules]


@router.post("/campaigns/{campaign_id}/automation-rules", status_code=201)
def create_automation_rule(
    campaign_id: int,
    payload: AutomationRuleCreate,
    db: Session = Depends(get_db),
    user: User = Depends(automation_roles),
):
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    if campaign.status not in {"Approved", "Scheduled", "Running", "Completed"}:
        raise HTTPException(
            status_code=409,
            detail="Follow-up rules can only be added to approved campaigns.",
        )
    selected_channels = set(campaign.channels or [])
    if not {payload.source_channel, payload.fallback_channel}.issubset(selected_channels):
        raise HTTPException(
            status_code=422,
            detail="Select both the original and follow-up channels in the campaign first.",
        )
    campaign_content_approved = (
        db.query(CampaignContent.id)
        .filter(
            CampaignContent.campaign_id == campaign.id,
            CampaignContent.status == "Approved",
            CampaignContent.channel == payload.fallback_channel,
        )
        .first()
        is not None
    )
    generated_content_approved = (
        db.query(GeneratedContent.id)
        .filter(
            GeneratedContent.campaign_id == campaign.id,
            GeneratedContent.status == "Approved",
            GeneratedContent.is_archived.is_(False),
            GeneratedContent.channel == payload.fallback_channel,
        )
        .first()
        is not None
    )
    if not campaign_content_approved and not generated_content_approved:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Approved content is required for the "
                f"{payload.fallback_channel} follow-up channel."
            ),
        )
    duplicate = (
        db.query(AutomationRule)
        .filter(
            AutomationRule.campaign_id == campaign_id,
            AutomationRule.source_channel == payload.source_channel,
            AutomationRule.fallback_channel == payload.fallback_channel,
            AutomationRule.unopened_hours == payload.unopened_hours,
        )
        .first()
    )
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="This automation rule already exists.")

    rule = AutomationRule(
        campaign_id=campaign.id,
        created_by=user.id,
        source_channel=payload.source_channel,
        fallback_channel=payload.fallback_channel,
        unopened_hours=payload.unopened_hours,
        enabled=payload.enabled,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return _rule_dict(rule)


@router.patch("/automation-rules/{rule_id}")
def set_automation_rule_enabled(
    rule_id: int,
    payload: AutomationRuleEnabled,
    db: Session = Depends(get_db),
    user: User = Depends(automation_roles),
):
    rule = db.get(AutomationRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Automation rule not found.")
    rule.enabled = payload.enabled
    db.commit()
    db.refresh(rule)
    return _rule_dict(rule)
