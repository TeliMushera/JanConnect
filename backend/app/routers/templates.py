import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import cast, or_, Text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.template import Template
from app.schemas.template import (
    TemplateCreate,
    TemplateUpdate,
    TemplateResponse,
)
from app.routers.auth import get_current_user, require_role
from app.models.user import User

router = APIRouter(
    prefix="/api/templates",
    tags=["Templates"],
    dependencies=[Depends(get_current_user)],
)


@router.post("/", response_model=TemplateResponse, status_code=201)
def create_template(
    data: TemplateCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin", "Campaign Manager", "Communication Team")),
):
    template_data = data.model_dump()
    template_data["created_by"] = user.id
    template = Template(**template_data)
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


@router.get("/", response_model=list[TemplateResponse])
def list_templates(
    search: str | None = None,
    category: str | None = None,
    language: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Template)

    if search:
        search_pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Template.name.ilike(search_pattern),
                Template.content.ilike(search_pattern),
                cast(Template.tags, Text).ilike(search_pattern),
            )
        )
    if category:
        query = query.filter(Template.category == category)
    if language:
        query = query.filter(Template.language == language)

    return query.order_by(Template.created_at.desc()).all()


@router.get("/{template_id}", response_model=TemplateResponse)
def get_template(template_id: int, db: Session = Depends(get_db)):
    template = db.query(Template).filter(
        Template.id == template_id
    ).first()

    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    return template


@router.put("/{template_id}", response_model=TemplateResponse)
def update_template(
    template_id: int,
    data: TemplateUpdate,
    db: Session = Depends(get_db),
):
    template = db.query(Template).filter(
        Template.id == template_id
    ).first()

    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(template, field, value)

    db.commit()
    db.refresh(template)
    return template


@router.post("/{template_id}/preview")
def preview_template(
    template_id: int,
    sample_data: dict,
    db: Session = Depends(get_db),
):
    template = db.query(Template).filter(
        Template.id == template_id
    ).first()

    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    content = template.content

    sample_values = {str(key).casefold(): value for key, value in sample_data.items()}
    content = re.sub(
        r"\{(\w+)\}",
        lambda match: str(
            sample_values.get(match.group(1).casefold(), match.group(0))
        ),
        content,
    )

    placeholders = re.findall(r"\{(\w+)\}", content)

    return {
        "template_id": template.id,
        "preview": content,
        "unfilled_placeholders": placeholders,
    }


@router.delete("/{template_id}", status_code=204)
def delete_template(template_id: int, db: Session = Depends(get_db)):
    template = db.query(Template).filter(
        Template.id == template_id
    ).first()

    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    db.delete(template)
    db.commit()
    return None
