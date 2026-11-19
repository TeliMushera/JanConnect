from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.campaign import Campaign
from app.models.segment import Segment
from app.schemas.campaign import (
    CampaignCreate,
    CampaignUpdate,
    CampaignResponse,
)
from app.models.user import User
from app.routers.auth import get_current_user, require_role

router = APIRouter(
    prefix="/api/campaigns",
    tags=["Campaigns"],
    dependencies=[Depends(get_current_user)],
)
campaign_manager = require_role("Admin", "Campaign Manager")
campaign_creator = require_role("Admin", "Campaign Manager", "Communication Team")

VALID_STATUSES = {
    "Draft", "In Review", "Approved", "Scheduled",
    "Running", "Completed", "Failed", "Cancelled",
}



@router.post("/", response_model=CampaignResponse, status_code=201)
def create_campaign(
    data: CampaignCreate,
    db: Session = Depends(get_db),
    user: User = Depends(campaign_creator),
):
    campaign_data = data.model_dump()
    campaign_data["created_by"] = user.id

    # Automatically assign High priority to Emergency Alerts.
    if campaign_data["campaign_type"].strip().lower() == "emergency alert":
        campaign_data["priority"] = "High"

    # Verify that every selected segment exists.
    segment_ids = campaign_data["target_segments"]

    if segment_ids:
        existing_segments = (
            db.query(Segment.id)
            .filter(Segment.id.in_(segment_ids))
            .all()
        )

        existing_segment_ids = {segment_id for (segment_id,) in existing_segments}
        invalid_segment_ids = set(segment_ids) - existing_segment_ids

        if invalid_segment_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid segment IDs: {sorted(invalid_segment_ids)}",
            )

    campaign = Campaign(**campaign_data)
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    return campaign


@router.get("/", response_model=list[CampaignResponse])
def list_campaigns(
    search: str | None = None,
    status: str | None = None,
    campaign_type: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Campaign)

    if search:
        query = query.filter(Campaign.title.ilike(f"%{search}%"))
    if status:
        query = query.filter(Campaign.status == status)
    if campaign_type:
        query = query.filter(Campaign.campaign_type == campaign_type)

    return query.order_by(Campaign.created_at.desc()).all()


@router.get("/{campaign_id}", response_model=CampaignResponse)
def get_campaign(campaign_id: int, db: Session = Depends(get_db)):
    campaign = db.query(Campaign).filter(
        Campaign.id == campaign_id
    ).first()

    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    return campaign


@router.put("/{campaign_id}", response_model=CampaignResponse)
def update_campaign(
    campaign_id: int,
    data: CampaignUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(campaign_manager),
):
    campaign = db.query(Campaign).filter(
        Campaign.id == campaign_id
    ).first()

    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    updates = data.model_dump(exclude_unset=True)

    start_date = updates.get("start_date", campaign.start_date)
    end_date = updates.get("end_date", campaign.end_date)
    if start_date and end_date and start_date.replace(tzinfo=None) > end_date.replace(tzinfo=None):
        raise HTTPException(
            status_code=422,
            detail="End date must be on or after the start date.",
        )

    if (updates.get("campaign_type") or "").strip().lower() == "emergency alert":
        updates["priority"] = "High"

    segment_ids = updates.get("target_segments")
    if segment_ids is not None:
        existing_segment_ids = {
            segment_id
            for (segment_id,) in db.query(Segment.id)
            .filter(Segment.id.in_(segment_ids))
            .all()
        }
        invalid_segment_ids = set(segment_ids) - existing_segment_ids
        if invalid_segment_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid segment IDs: {sorted(invalid_segment_ids)}",
            )

    for field, value in updates.items():
        setattr(campaign, field, value)

    if campaign.campaign_type.strip().lower() == "emergency alert":
        campaign.priority = "High"

    db.commit()
    db.refresh(campaign)
    return campaign


@router.patch("/{campaign_id}/status", response_model=CampaignResponse)
def change_campaign_status(
    campaign_id: int,
    status: str,
    db: Session = Depends(get_db),
    user: User = Depends(campaign_manager),
):
    if status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid campaign status")

    campaign = db.query(Campaign).filter(
        Campaign.id == campaign_id
    ).first()

    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    campaign.status = status
    db.commit()
    db.refresh(campaign)
    return campaign


@router.post("/{campaign_id}/clone", response_model=CampaignResponse, status_code=201)
def clone_campaign(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(campaign_manager),
):
    original = db.query(Campaign).filter(
        Campaign.id == campaign_id
    ).first()

    if not original:
        raise HTTPException(status_code=404, detail="Campaign not found")

    cloned = Campaign(
        title=f"{original.title} (Copy)",
        description=original.description,
        campaign_type=original.campaign_type,
        objective=original.objective,
        target_segments=original.target_segments or [],
        channels=original.channels or [],
        priority=(
            "High"
            if original.campaign_type.strip().lower() == "emergency alert"
            else original.priority
        ),
        created_by=user.id,
        start_date=original.start_date,
        end_date=original.end_date,
        status="Draft",
    )

    db.add(cloned)
    db.commit()
    db.refresh(cloned)
    return cloned


@router.delete("/{campaign_id}", status_code=204)
def delete_campaign(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin")),
):
    campaign = db.query(Campaign).filter(
        Campaign.id == campaign_id
    ).first()

    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    db.delete(campaign)
    db.commit()
    return None
