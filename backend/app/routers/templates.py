import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.template import Template
from app.schemas.template import (
    TemplateCreate,
    TemplateUpdate,
    TemplateResponse,
)

router = APIRouter(prefix="/api/templates", tags=["Templates"])


@router.post("/", response_model=TemplateResponse, status_code=201)
def create_template(data: TemplateCreate, db: Session = Depends(get_db)):
    template = Template(**data.model_dump())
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
        query = query.filter(
            Template.name.ilike(f"%{search}%")
            | Template.content.ilike(f"%{search}%")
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

    for key, value in sample_data.items():
        content = content.replace("{" + key + "}", str(value))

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
