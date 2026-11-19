from pydantic import BaseModel, ConfigDict, Field


class TemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    template_type: str = "Awareness"
    content: str = Field(min_length=1)
    category: str = "General"
    tags: list[str] = Field(default_factory=list)
    language: str = "English"
    created_by: int | None = None


class TemplateUpdate(BaseModel):
    name: str | None = None
    template_type: str | None = None
    content: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    language: str | None = None


class TemplateResponse(BaseModel):
    id: int
    name: str
    template_type: str
    content: str
    category: str
    tags: list
    language: str
    created_by: int

    model_config = ConfigDict(from_attributes=True)
