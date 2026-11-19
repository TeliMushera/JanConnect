
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audience_member import AudienceMember
from app.schemas.audience import (
    AudienceMemberCreate,
    AudienceMemberResponse,
)

import io

import pandas as pd
from fastapi import File, UploadFile
from pydantic import ValidationError

from app.schemas.audience_upload import (
    AudienceUploadFailure,
    AudienceUploadSummary,
)
from app.routers.auth import get_current_user

router = APIRouter(
    prefix="/api/audience",
    tags=["Audience Management"],
    dependencies=[Depends(get_current_user)],
)


def check_duplicates(db: Session, data: dict, exclude_id: int | None = None):
    query = db.query(AudienceMember)

    if exclude_id is not None:
        query = query.filter(AudienceMember.id != exclude_id)

    conditions = []

    if data.get("email"):
        conditions.append(AudienceMember.email == data["email"])

    if data.get("phone"):
        conditions.append(AudienceMember.phone == data["phone"])

    if conditions and query.filter(or_(*conditions)).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An audience member with this email or phone already exists.",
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
    data = member_data.model_dump()
    check_duplicates(db, data)

    member = AudienceMember(**data)
    db.add(member)

    try:
        db.commit()
        db.refresh(member)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An audience member with this email or phone already exists.",
        )

    return member


@router.get("/", response_model=list[AudienceMemberResponse])
def get_audience_members(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: str | None = None,
    language: str | None = None,
    city: str | None = None,
    occupation: str | None = None,
    sort_by: str = Query("id", pattern="^(id|name|city|created_at)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
):
    query = db.query(AudienceMember)

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                AudienceMember.name.ilike(term),
                AudienceMember.email.ilike(term),
                AudienceMember.phone.ilike(term),
            )
        )

    if language:
        query = query.filter(
            AudienceMember.preferred_language.ilike(language.strip())
        )

    if city:
        query = query.filter(AudienceMember.city.ilike(city.strip()))

    if occupation:
        query = query.filter(
            AudienceMember.occupation.ilike(occupation.strip())
        )

    sort_column = getattr(AudienceMember, sort_by)
    query = query.order_by(
        sort_column.asc() if sort_order == "asc" else sort_column.desc()
    )

    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.get("/stats")
def get_audience_stats(db: Session = Depends(get_db)):
    total_members = db.query(AudienceMember).count()

    language_stats = (
        db.query(
            AudienceMember.preferred_language,
            func.count(AudienceMember.id),
        )
        .group_by(AudienceMember.preferred_language)
        .all()
    )

    city_stats = (
        db.query(
            AudienceMember.city,
            func.count(AudienceMember.id),
        )
        .filter(AudienceMember.city.isnot(None))
        .group_by(AudienceMember.city)
        .all()
    )

    channel_stats = (
        db.query(
            AudienceMember.preferred_channel,
            func.count(AudienceMember.id),
        )
        .group_by(AudienceMember.preferred_channel)
        .all()
    )

    return {
        "total_members": total_members,
        "by_language": {
            language: count for language, count in language_stats
        },
        "by_city": {
            city: count for city, count in city_stats
        },
        "by_channel": {
            channel: count for channel, count in channel_stats
        },
    }



@router.post("/bulk-upload", response_model=AudienceUploadSummary)
def bulk_upload_audience(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    filename = (file.filename or "").lower()

    if not filename.endswith((".csv", ".xlsx", ".xls")):
        raise HTTPException(
            status_code=400,
            detail="Upload a CSV or Excel file (.csv, .xlsx, .xls).",
        )

    try:
        contents = file.file.read()

        if filename.endswith(".csv"):
            dataframe = pd.read_csv(io.BytesIO(contents), dtype=str)
        else:
            dataframe = pd.read_excel(io.BytesIO(contents), dtype=str)
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not read the file. Check that it is a valid CSV or Excel file.",
        )
    finally:
        file.file.close()

    dataframe.columns = [str(column).strip().lower() for column in dataframe.columns]

    required_columns = {"name"}
    if not required_columns.issubset(set(dataframe.columns)):
        raise HTTPException(
            status_code=400,
            detail="The file must contain a 'name' column. Use the provided CSV template format.",
        )

    allowed_columns = set(AudienceMember.__table__.columns.keys()) - {
        "id",
        "created_at",
    }

    added = 0
    failures = []

    for index, row in dataframe.iterrows():
        row_number = int(index) + 2
        data = {}

        for column in allowed_columns:
            if column in dataframe.columns:
                value = row[column]
                if pd.isna(value) or str(value).strip() == "":
                    data[column] = None
                else:
                    data[column] = str(value).strip()

        data.setdefault("preferred_language", "English")
        data.setdefault("preferred_channel", "SMS")
        data.setdefault("consent_status", False)

        try:
            validated = AudienceMemberCreate.model_validate(data)
            clean_data = validated.model_dump()

            check_duplicates(db, clean_data)

            member = AudienceMember(**clean_data)
            db.add(member)
            db.flush()
            db.commit()
            added += 1

        except (ValidationError, HTTPException, IntegrityError) as exc:
            db.rollback()

            if isinstance(exc, ValidationError):
                reason = "; ".join(
                    error["msg"] for error in exc.errors()
                )
            elif isinstance(exc, HTTPException):
                reason = str(exc.detail)
            else:
                reason = "Database error while saving this row."

            failures.append(
                AudienceUploadFailure(
                    row=row_number,
                    email=str(data.get("email") or ""),
                    reason=reason,
                )
            )

    return AudienceUploadSummary(
        total_rows=len(dataframe),
        added=added,
        failed=len(failures),
        failures=failures,
    )



@router.get(
    "/{member_id}",
    response_model=AudienceMemberResponse,
)
def get_audience_member(
    member_id: int,
    db: Session = Depends(get_db),
):
    member = db.query(AudienceMember).filter(
        AudienceMember.id == member_id
    ).first()

    if member is None:
        raise HTTPException(status_code=404, detail="Audience member not found")

    return member


@router.put(
    "/{member_id}",
    response_model=AudienceMemberResponse,
)
def update_audience_member(
    member_id: int,
    member_data: AudienceMemberCreate,
    db: Session = Depends(get_db),
):
    member = db.query(AudienceMember).filter(
        AudienceMember.id == member_id
    ).first()

    if member is None:
        raise HTTPException(status_code=404, detail="Audience member not found")

    data = member_data.model_dump()
    check_duplicates(db, data, exclude_id=member_id)

    for key, value in data.items():
        setattr(member, key, value)

    try:
        db.commit()
        db.refresh(member)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An audience member with this email or phone already exists.",
        )

    return member


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_audience_member(
    member_id: int,
    db: Session = Depends(get_db),
):
    member = db.query(AudienceMember).filter(
        AudienceMember.id == member_id
    ).first()

    if member is None:
        raise HTTPException(status_code=404, detail="Audience member not found")

    db.delete(member)
    db.commit()
    return None
