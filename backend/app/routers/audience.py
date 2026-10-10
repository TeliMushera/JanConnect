
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audience_member import AudienceMember
from app.schemas.audience import (
    AudienceMemberCreate,
    AudienceMemberResponse,
)


router = APIRouter(
    prefix="/api/audience",
    tags=["Audience Management"],
)


@router.post(
    "/",
    response_model=AudienceMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_audience_member(
    member_data: AudienceMemberCreate,
    db: Session = Depends(get_db),
):
    member = AudienceMember(**member_data.model_dump())

    db.add(member)
    db.commit()
    db.refresh(member)

    return member


@router.get(
    "/",
    response_model=list[AudienceMemberResponse],
)
def get_audience_members(
    db: Session = Depends(get_db),
):
    return (
        db.query(AudienceMember)
        .order_by(AudienceMember.id.desc())
        .all()
    )


@router.get(
    "/{member_id}",
    response_model=AudienceMemberResponse,
)
def get_audience_member(
    member_id: int,
    db: Session = Depends(get_db),
):
    member = (
        db.query(AudienceMember)
        .filter(AudienceMember.id == member_id)
        .first()
    )

    if member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audience member not found",
        )

    return member