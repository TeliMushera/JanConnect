from typing import Literal

from pydantic import BaseModel, Field, model_validator


CampaignType = Literal[
    "awareness", "emergency alert", "education", "announcement"
]
Tone = Literal["formal", "friendly", "urgent"]
Language = Literal[
    "Hindi",
    "Kannada",
    "Tamil",
    "Telugu",
    "Marathi",
    "Bengali",
    "Gujarati",
    "Malayalam",
    "Punjabi",
    "Urdu",
]


class GenerateRequest(BaseModel):
    campaign_type: CampaignType
    topic: str = Field(min_length=3, max_length=500)
    audience: str = Field(min_length=2, max_length=500)
    tone: Tone
    length: Literal["SMS short", "email long"] = "SMS short"
    channel: Literal["SMS", "WhatsApp", "Email", "Push"] = "SMS"
    key_points: list[str] = Field(default_factory=list, max_length=12)
    campaign_id: int | None = Field(default=None, gt=0)


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    target_language: Language
    source_language: str = Field(default="English", max_length=40)
    campaign_id: int | None = Field(default=None, gt=0)
    message_id: int | None = Field(default=None, gt=0)
    force_refresh: bool = False


class BulkTranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    target_languages: list[Language] = Field(min_length=1, max_length=10)
    source_language: str = Field(default="English", max_length=40)
    campaign_id: int | None = Field(default=None, gt=0)
    message_id: int | None = Field(default=None, gt=0)
    force_refresh: bool = False


class TranslationUpdate(BaseModel):
    text: str = Field(min_length=1, max_length=10000)


class PersonalizeRequest(BaseModel):
    base_message: str = Field(min_length=1, max_length=10000)
    mode: Literal["placeholders", "ai"] = "placeholders"
    recipient: dict[str, str | int | None]
    language: str | None = None
    channel: Literal["SMS", "WhatsApp", "Email", "Push"] = "SMS"


class VariantRequest(BaseModel):
    campaign_id: int = Field(gt=0)
    base_message: str = Field(min_length=1, max_length=10000)
    segments: list[str] = Field(min_length=1, max_length=20)
    language: str = "English"


class VariantUpdate(BaseModel):
    text: str = Field(min_length=1, max_length=10000)


class ContentUpdate(BaseModel):
    message: str = Field(min_length=1, max_length=10000)


class HistoryTitleUpdate(BaseModel):
    title: str = Field(min_length=3, max_length=500)


class SaveTemplateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)


class Recipient(BaseModel):
    name: str = ""
    age: int | None = None
    occupation: str = ""
    city: str = ""
    language: str = "English"
    role: str = ""


class PreviewRequest(BaseModel):
    variant_id: int | None = Field(default=None, gt=0)
    base_message: str | None = Field(default=None, max_length=10000)
    recipient: Recipient
    channel: Literal["SMS", "WhatsApp", "Email", "Push"] = "SMS"


class ToneRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    campaign_type: CampaignType = "awareness"
    channel: Literal["SMS", "WhatsApp", "Email", "Push"] = "SMS"
    content_id: int | None = Field(default=None, gt=0)


class ImproveToneRequest(ToneRequest):
    target_tone: Literal["formal", "friendly", "shorter", "urgent", "suggestion"]
    instruction: str | None = Field(default=None, max_length=500)


class ReviewRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    channel: Literal["SMS", "WhatsApp", "Email", "Push"] = "SMS"
    campaign_id: int | None = Field(default=None, gt=0)
    content_id: int | None = Field(default=None, gt=0)
    campaign_content_id: int | None = Field(default=None, gt=0)


class ReviewFixRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    channel: Literal["SMS", "WhatsApp", "Email", "Push"] = "SMS"
    issues: list[str] = Field(min_length=1, max_length=30)


class ComplianceRuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    rule_type: Literal["banned_word", "mandatory_phrase", "max_length"]
    value: str = Field(min_length=1, max_length=1000)
    channel: str | None = Field(default=None, max_length=30)
    is_active: bool = True

    @model_validator(mode="after")
    def validate_max_length(self):
        if self.rule_type == "max_length":
            try:
                if int(self.value) < 1:
                    raise ValueError
            except ValueError as exc:
                raise ValueError("Maximum length must be a positive integer.") from exc
        return self


class ComplianceRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    rule_type: Literal["banned_word", "mandatory_phrase", "max_length"] | None = None
    value: str | None = Field(default=None, min_length=1, max_length=1000)
    channel: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None

    @model_validator(mode="after")
    def validate_max_length(self):
        if self.rule_type == "max_length" and self.value is not None:
            try:
                if int(self.value) < 1:
                    raise ValueError
            except ValueError as exc:
                raise ValueError("Maximum length must be a positive integer.") from exc
        return self


class ApprovalRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)


class PipelineRequest(BaseModel):
    campaign_type: CampaignType
    topic: str = Field(min_length=3, max_length=500)
    audience: str = Field(min_length=2, max_length=500)
    tone: Tone = "friendly"
    length: Literal["SMS short", "email long"] = "SMS short"
    channel: Literal["SMS", "WhatsApp", "Email", "Push"] = "SMS"
    key_points: list[str] = Field(default_factory=list, max_length=12)
    target_languages: list[Language] = Field(default_factory=list, max_length=10)
    segments: list[str] = Field(default_factory=list, max_length=20)
    language: str = "English"
