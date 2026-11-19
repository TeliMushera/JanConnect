from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.segment import Segment
from app.models.audience_member import AudienceMember
from app.schemas.segment import (
    SegmentCreate,
    SegmentUpdate,
    SegmentResponse,
    SegmentPreviewRequest,
    SegmentPreviewResponse,
    SegmentMembersResponse,
)
from app.services.segment_rule_engine import build_segment_query
from app.routers.auth import get_current_user


router = APIRouter(
    prefix="/api/segments",
    tags=["Audience Segmentation"],
    dependencies=[Depends(get_current_user)],
)


def get_filter_rules(segment_rules):
    return segment_rules.model_dump()


def serialize_member(member):
    return {
        "id": member.id,
        "name": member.name,
        "email": member.email,
        "phone": member.phone,
        "age": member.age,
        "gender": member.gender,
        "city": member.city,
        "state": member.state,
        "preferred_language": member.preferred_language,
        "occupation": member.occupation,
        "organization_department": member.organization_department,
        "preferred_channel": member.preferred_channel,
        "consent_status": member.consent_status,
    }


def get_segment_or_404(db: Session, segment_id: int):
    segment = db.query(Segment).filter(Segment.id == segment_id).first()
    if not segment:
        raise HTTPException(status_code=404, detail="Segment not found.")
    return segment


def get_matching_query(db: Session, filter_rules: dict):
    try:
        return build_segment_query(db, filter_rules)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/preview", response_model=SegmentPreviewResponse)
def preview_segment(
    request: SegmentPreviewRequest,
    db: Session = Depends(get_db),
):
    rules = get_filter_rules(request.filter_rules)
    query = get_matching_query(db, rules)

    return {
        "member_count": query.count(),
        "sample_members": [
            serialize_member(member)
            for member in query.limit(request.sample_size).all()
        ],
    }


@router.post("/", response_model=SegmentResponse, status_code=status.HTTP_201_CREATED)
def create_segment(
    data: SegmentCreate,
    db: Session = Depends(get_db),
):
    segment = Segment(
        name=data.name.strip(),
        description=data.description,
        filter_rules=get_filter_rules(data.filter_rules),
    )
    db.add(segment)

    try:
        db.commit()
        db.refresh(segment)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A segment with this name already exists.",
        ) from exc

    return segment


@router.get("/")
def list_segments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    search: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Segment)

    if search:
        query = query.filter(Segment.name.ilike(f"%{search.strip()}%"))

    total = query.count()
    segments = (
        query.order_by(Segment.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    results = []
    for segment in segments:
        member_count_error = None
        try:
            member_count = get_matching_query(db, segment.filter_rules or {}).count()
        except HTTPException as exc:
            member_count = None
            member_count_error = exc.detail

        results.append({
            "id": segment.id,
            "name": segment.name,
            "description": segment.description,
            "filter_rules": segment.filter_rules or {},
            "created_at": segment.created_at,
            "member_count": member_count,
            "member_count_error": member_count_error,
        })

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "segments": results,
    }


@router.get("/{segment_id}", response_model=SegmentResponse)
def get_segment(
    segment_id: int,
    db: Session = Depends(get_db),
):
    return get_segment_or_404(db, segment_id)


@router.put("/{segment_id}", response_model=SegmentResponse)
def update_segment(
    segment_id: int,
    data: SegmentUpdate,
    db: Session = Depends(get_db),
):
    segment = get_segment_or_404(db, segment_id)
    updates = data.model_dump(exclude_unset=True)

    if "name" in updates and updates["name"] is not None:
        segment.name = updates["name"].strip()

    if "description" in updates:
        segment.description = updates["description"]

    if "filter_rules" in updates and updates["filter_rules"] is not None:
        segment.filter_rules = get_filter_rules(data.filter_rules)

    try:
        db.commit()
        db.refresh(segment)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A segment with this name already exists.",
        ) from exc

    return segment


@router.delete("/{segment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_segment(
    segment_id: int,
    db: Session = Depends(get_db),
):
    segment = get_segment_or_404(db, segment_id)
    db.delete(segment)
    db.commit()


@router.get("/{segment_id}/members", response_model=SegmentMembersResponse)
def get_segment_members(
    segment_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    segment = get_segment_or_404(db, segment_id)
    query = get_matching_query(db, segment.filter_rules or {})

    total = query.count()
    members = (
        query.order_by(AudienceMember.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "members": [serialize_member(member) for member in members],
    }
