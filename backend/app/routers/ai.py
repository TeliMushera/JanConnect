import hashlib
import json
import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.ai_content import (
    ApprovalAudit,
    CampaignContent,
    ComplianceRule,
    ContentReview,
    ContentTranslation,
    ContentVariant,
    GeneratedContent,
    ToneAnalysis,
)
from app.models.campaign import Campaign
from app.models.template import Template
from app.models.user import User
from app.routers.auth import get_current_user, require_role
from app.schemas.ai import (
    ApprovalRequest,
    BulkTranslateRequest,
    ComplianceRuleCreate,
    ComplianceRuleUpdate,
    ContentUpdate,
    GenerateRequest,
    HistoryTitleUpdate,
    ImproveToneRequest,
    PersonalizeRequest,
    PipelineRequest,
    PreviewRequest,
    ReviewRequest,
    ReviewFixRequest,
    SaveTemplateRequest,
    ToneRequest,
    TranslateRequest,
    TranslationUpdate,
    VariantRequest,
    VariantUpdate,
)
from app.services.ai_limit import enforce_ai_rate_limit
from app.services.llm_client import generate_text
from app.services.prompts import build_generation_prompt, build_translation_prompt
from app.core.config import settings


router = APIRouter(prefix="/ai", tags=["AI content workflow"])
pipeline_router = APIRouter(prefix="/campaigns", tags=["Campaign content pipeline"])

SUPPORTED_LANGUAGES = {
    "Hindi", "Kannada", "Tamil", "Telugu", "Marathi",
    "Bengali", "Gujarati", "Malayalam", "Punjabi", "Urdu",
}
_protected_pattern = re.compile(
    r"\{[^{}]+\}|\[[^\[\]]+\]|https?://[^\s]+|www\.[^\s]+|"
    r"\b(?:\d{1,4}[/-]){1,2}\d{1,4}\b|\b\d+(?:[.,]\d+)*%?\b"
)


def _normalize_language(value: str) -> str:
    if value.strip().lower() == "english":
        return "English"
    return next(
        (language for language in SUPPORTED_LANGUAGES if language.lower() == value.strip().lower()),
        value.strip(),
    )


def ai_user(user: User = Depends(get_current_user)) -> User:
    enforce_ai_rate_limit(user.id)
    return user


def _ensure_campaign(db: Session, campaign_id: int | None) -> Campaign | None:
    if campaign_id is None:
        return None
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return campaign


def _sms_length_limit(text: str, channel: str) -> str:
    if channel.lower() != "sms" or len(text) <= 160:
        return text

    def shorten_at_word_boundary(value: str, limit: int) -> str:
        shortened = value[:limit].rstrip()
        if len(shortened) < len(value) and any(
            character.isspace() for character in shortened
        ):
            words = shortened.rsplit(maxsplit=1)
            if len(words) > 1:
                shortened = words[0]
        return shortened

    required_prefix = "Hello [Name] from [City]. "
    if text.startswith(required_prefix):
        body = text[len(required_prefix):]
        available = 160 - len(required_prefix)
        return required_prefix + shorten_at_word_boundary(body, available)
    result = shorten_at_word_boundary(text, 160)
    if "[Name]" in result and "[City]" in result:
        return result
    body = re.sub(r"\[(?:Name|City)\]", "", text, flags=re.I).strip()
    available = 160 - len(required_prefix)
    return required_prefix + shorten_at_word_boundary(body, available)


def _ensure_required_placeholders(text: str) -> str:
    normalized = re.sub(r"\{name\}|\[name\]", "[Name]", text, flags=re.I)
    normalized = re.sub(r"\{city\}|\[city\]", "[City]", normalized, flags=re.I)
    if "[Name]" in normalized and "[City]" in normalized:
        return normalized
    body = re.sub(r"\[(?:Name|City)\]", "", normalized, flags=re.I)
    return f"Hello [Name] from [City]. {body.strip()}"


def _normalize_title(value: str) -> str:
    return " ".join(value.split())


def _title_key(value: str) -> str:
    return _normalize_title(value).casefold()


def _json_from_ai(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.I)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < start:
        raise HTTPException(
            status_code=502,
            detail="The AI returned an invalid structured response. Please retry.",
        )
    try:
        result = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=502,
            detail="The AI returned an invalid structured response. Please retry.",
        ) from exc
    if not isinstance(result, dict):
        raise HTTPException(status_code=502, detail="Invalid response from AI provider.")
    return result


def _make_translation(
    db: Session,
    *,
    text: str,
    source_language: str,
    target_language: str,
    user: User,
    campaign_id: int | None = None,
    message_id: int | None = None,
    force_refresh: bool = False,
) -> ContentTranslation:
    _ensure_campaign(db, campaign_id)
    if target_language not in SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=422, detail="Unsupported target language.")
    source_hash = hashlib.sha256(
        f"{source_language.lower()}|{target_language.lower()}|{text}".encode("utf-8")
    ).hexdigest()
    cached = None if force_refresh else (
        db.query(ContentTranslation)
        .filter(
            ContentTranslation.source_hash == source_hash,
            ContentTranslation.target_language == target_language,
            ContentTranslation.created_by == user.id,
            ContentTranslation.status == "Auto-translated",
        )
        .order_by(ContentTranslation.created_at.desc())
        .first()
    )
    if cached is not None:
        translated = cached.translated_text
    else:
        replacements: dict[str, str] = {}

        def protect(match: re.Match[str]) -> str:
            token = f"ZXQPH{len(replacements):04d}QXZ"
            replacements[token] = match.group(0)
            return token

        protected_text = _protected_pattern.sub(protect, text)
        translated = generate_text(
            build_translation_prompt(
                protected_text,
                source_language=source_language,
                target_language=target_language,
            )
        )
        for token, original in replacements.items():
            if translated.count(token) != 1:
                raise HTTPException(
                    status_code=502,
                    detail="The translation did not preserve all protected values. Please retry.",
                )
            translated = translated.replace(token, original)

    record = ContentTranslation(
        campaign_id=campaign_id,
        message_id=message_id,
        created_by=user.id,
        source_text=text,
        translated_text=translated,
        source_hash=source_hash,
        source_language=source_language,
        target_language=target_language,
        status="Auto-translated",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _generate(
    db: Session,
    data: GenerateRequest,
    user: User,
    campaign_id: int | None = None,
) -> tuple[GeneratedContent, bool]:
    actual_campaign_id = campaign_id or data.campaign_id
    _ensure_campaign(db, actual_campaign_id)
    title = _normalize_title(data.topic)
    prompt = build_generation_prompt(
        campaign_type=data.campaign_type,
        topic=title,
        audience=data.audience,
        tone=data.tone,
        length=data.length,
        channel=data.channel,
        key_points=data.key_points,
    )
    generated_text = _ensure_required_placeholders(generate_text(prompt).strip())
    sms_shortened = data.channel.lower() == "sms" and len(generated_text) > 160
    output = _sms_length_limit(generated_text, data.channel)
    matching_records = (
        db.query(GeneratedContent)
        .filter(
            GeneratedContent.created_by == user.id,
            GeneratedContent.campaign_id == actual_campaign_id,
            GeneratedContent.is_archived.is_(False),
        )
        .order_by(GeneratedContent.created_at.desc(), GeneratedContent.id.desc())
        .all()
    )
    record = next(
        (
            item
            for item in matching_records
            if _title_key(item.topic) == _title_key(title)
            and item.status in {"Draft", "Needs Changes"}
        ),
        None,
    )
    if record is None:
        record = GeneratedContent(
            campaign_id=actual_campaign_id,
            created_by=user.id,
            campaign_type=data.campaign_type,
            topic=title,
            channel=data.channel,
            prompt=prompt,
            output=output,
        )
        db.add(record)
    else:
        record.campaign_type = data.campaign_type
        record.topic = title
        record.channel = data.channel
        record.prompt = prompt
        record.output = output
        record.status = "Draft"
        record.created_at = datetime.now()
        db.query(CampaignContent).filter(
            CampaignContent.generated_content_id == record.id,
            CampaignContent.language == "English",
            CampaignContent.segment == "All",
            CampaignContent.status != "Approved",
        ).update({"text": output, "status": "Draft"})
    db.commit()
    db.refresh(record)
    return record, sms_shortened


def _personalize_text(base_message: str, recipient: dict) -> str:
    result = base_message
    for key, value in recipient.items():
        if value is not None and str(value).strip():
            result = re.sub(
                rf"\{{{re.escape(key)}\}}|\[{re.escape(key)}\]",
                lambda _: str(value),
                result,
                flags=re.I,
            )
    return result


def _tone_rules(text: str, channel: str) -> list[str]:
    suggestions: list[str] = []
    if channel.lower() == "sms" and len(text) > 160:
        suggestions.append("Shorten the SMS to 160 characters or fewer.")
    if text.count("!") > 2:
        suggestions.append("Reduce repeated exclamation marks for a calmer message.")
    words = re.findall(r"\b[A-Z]{4,}\b", text)
    if len(words) > 2:
        suggestions.append("Reduce all-caps words so the message is easier to read.")
    return suggestions


def _analyze_tone(
    db: Session,
    text: str,
    campaign_type: str,
    channel: str,
    content_id: int | None,
    user: User,
) -> dict:
    expected = (
        "urgent and calm"
        if campaign_type.lower() == "emergency alert"
        else "clear, respectful, and appropriate for public information"
    )
    prompt = (
        "Analyze this public-service message. Return only valid JSON with keys "
        '"detected_tone" (urgent, friendly, formal, harsh, neutral), '
        '"sentiment_score" (number from -1 to 1), "readability_level" '
        '(simple, moderate, complex), "clarity_score" (number from 0 to 100), '
        'and "suggestions" (array of short actionable strings). Do not invent '
        f"facts. Expected campaign tone: {expected}.\n\nMessage:\n{text}"
    )
    result = _json_from_ai(generate_text(prompt))
    allowed_tones = {"urgent", "friendly", "formal", "harsh", "neutral"}
    detected_tone = str(result.get("detected_tone", "neutral")).lower()
    detected_tone = detected_tone if detected_tone in allowed_tones else "neutral"
    try:
        sentiment = max(-1.0, min(1.0, float(result.get("sentiment_score", 0))))
        clarity = max(0.0, min(100.0, float(result.get("clarity_score", 50))))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Invalid tone analysis from AI provider.") from exc
    suggestions = result.get("suggestions", [])
    if not isinstance(suggestions, list):
        suggestions = []
    suggestions = [str(item) for item in suggestions[:8]]
    suggestions.extend(_tone_rules(text, channel))
    tone_matches_expectation = not (
        campaign_type.lower() == "emergency alert"
        and detected_tone in {"friendly", "harsh"}
    )
    if not tone_matches_expectation:
        suggestions.append(
            "This emergency alert sounds too casual or harsh; make it urgent, calm, and factual."
        )
    analysis = ToneAnalysis(
        content_id=content_id,
        created_by=user.id,
        text=text,
        detected_tone=detected_tone,
        sentiment_score=sentiment,
        readability_level=str(result.get("readability_level", "moderate")),
        clarity_score=clarity,
        suggestions=suggestions,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return {
        "id": analysis.id,
        "detected_tone": analysis.detected_tone,
        "sentiment_score": analysis.sentiment_score,
        "readability_level": analysis.readability_level,
        "clarity_score": analysis.clarity_score,
        "expected_tone": expected,
        "tone_matches_expectation": tone_matches_expectation,
        "suggestions": analysis.suggestions,
    }


def _review_content(
    db: Session,
    *,
    text: str,
    channel: str,
    campaign_id: int | None,
    content_id: int | None,
    campaign_content_id: int | None,
    user: User,
) -> dict:
    campaign_content = None
    if campaign_content_id is not None:
        campaign_content = db.query(CampaignContent).filter(
            CampaignContent.id == campaign_content_id
        ).first()
        if campaign_content is None:
            raise HTTPException(status_code=404, detail="Campaign content not found.")
        if campaign_content.created_by != user.id and user.role.name.lower() not in {
            "admin",
            "campaign manager",
        }:
            raise HTTPException(status_code=403, detail="You cannot review this content.")
        if content_id and content_id != campaign_content.generated_content_id:
            raise HTTPException(status_code=422, detail="Content IDs do not match.")
        content_id = campaign_content.generated_content_id
        campaign_id = campaign_id or campaign_content.campaign_id
        if content_id is None:
            raise HTTPException(
                status_code=409,
                detail="Campaign content must be linked to a generated content record.",
            )
    campaign = _ensure_campaign(db, campaign_id)
    content = None
    if content_id is not None:
        content = db.query(GeneratedContent).filter(
            GeneratedContent.id == content_id
        ).first()
        if content is None:
            raise HTTPException(status_code=404, detail="Generated content not found.")
        if content.created_by != user.id and user.role.name.lower() not in {
            "admin",
            "campaign manager",
        }:
            raise HTTPException(status_code=403, detail="You cannot review this content.")
        if campaign is None:
            campaign = _ensure_campaign(db, content.campaign_id)
        if campaign_content is not None and campaign_content.text != text:
            campaign_content.text = text
            campaign_content.status = "Draft"
        elif campaign_content is None and content.output != text:
            content.output = text
            content.status = "Draft"
            db.query(CampaignContent).filter(
                CampaignContent.generated_content_id == content.id,
                CampaignContent.language == "English",
                CampaignContent.segment == "All",
            ).update({"text": text, "status": "Draft"})

    prompt = (
        "Review this public communication. Check spelling and grammar, missing "
        "date/place/contact details (only when the message implies an event), "
        "unclear instructions, abusive or sensitive wording, misinformation-risk "
        "claims, and public communication quality. Return only JSON with "
        '"overall_score" (integer 0-100), "issues" (array of objects with '
        '"severity" as error/warning/info, "message", "excerpt", "suggested_fix", '
        'and "critical" boolean), and "suggestions" (array of concise fixes). Do not flag '
        "missing facts that are not relevant to the message. Each suggested_fix "
        "must be ready-to-use natural message copy that can directly replace the "
        "excerpt; never put instructions such as 'add a phone number' or 'include "
        "a date' in suggested_fix. Never invent missing contact details, links, "
        "dates, or times. If no truthful, grammatical replacement can be written, "
        "leave suggested_fix empty. For SMS, each suggested fix must keep the "
        "complete resulting message at or below 160 characters.\n\n"
        f"Campaign: {campaign.title if campaign else 'Unspecified'}\n"
        f"Channel: {channel}\nMessage:\n{text}"
    )
    result = _json_from_ai(generate_text(prompt))
    try:
        score = max(0, min(100, int(result.get("overall_score", 0))))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Invalid review score from AI provider.") from exc
    issues = result.get("issues", [])
    if not isinstance(issues, list):
        issues = []
    normalized_issues = []
    for issue in issues[:30]:
        if not isinstance(issue, dict):
            continue
        severity = str(issue.get("severity", "warning")).lower()
        if severity not in {"error", "warning", "info"}:
            severity = "warning"
        normalized_issues.append(
            {
                "severity": severity,
                "message": str(issue.get("message", "Review needed.")),
                "excerpt": str(issue.get("excerpt", "")),
                "suggested_fix": str(issue.get("suggested_fix", "")),
                "critical": bool(issue.get("critical", False)),
            }
        )

    active_rules = db.query(ComplianceRule).filter(
        ComplianceRule.is_active.is_(True)
    ).all()
    for rule in active_rules:
        if rule.channel and rule.channel.lower() != channel.lower():
            continue
        if rule.rule_type == "banned_word" and re.search(
            rf"\b{re.escape(rule.value)}\b", text, flags=re.IGNORECASE
        ):
            normalized_issues.append(
                {
                    "severity": "error",
                    "message": f"Contains banned term required to be avoided: {rule.value}.",
                    "excerpt": rule.value,
                    "suggested_fix": "",
                    "critical": True,
                }
            )
        elif rule.rule_type == "mandatory_phrase" and rule.value.lower() not in text.lower():
            normalized_issues.append(
                {
                    "severity": "error",
                    "message": f"Missing mandatory phrase: {rule.value}.",
                    "excerpt": "",
                    "suggested_fix": rule.value,
                    "critical": True,
                }
            )
        elif rule.rule_type == "max_length":
            try:
                max_length = int(rule.value)
            except ValueError:
                continue
            if len(text) > max_length:
                normalized_issues.append(
                    {
                        "severity": "error",
                        "message": f"Exceeds the {max_length}-character limit for {channel}.",
                        "excerpt": text[: min(len(text), 160)],
                        "suggested_fix": "",
                        "critical": True,
                    }
                )
    if channel.lower() == "sms" and len(text) > 160:
        normalized_issues.append(
            {
                "severity": "error",
                "message": "SMS messages must be 160 characters or fewer.",
                "excerpt": text[:160],
                "suggested_fix": "",
                "critical": True,
            }
        )
    score = max(0, score - 15 * sum(issue["critical"] for issue in normalized_issues))

    if content is None:
        content = GeneratedContent(
            campaign_id=campaign_id,
            created_by=user.id,
            campaign_type=campaign.campaign_type if campaign else "awareness",
            topic="Content submitted for review",
            channel=channel,
            prompt="Content submitted for AI quality and compliance review.",
            output=text,
        )
        db.add(content)
        db.flush()

    suggestions = result.get("suggestions", [])
    if not isinstance(suggestions, list):
        suggestions = []
    review = ContentReview(
        content_id=content.id,
        campaign_content_id=campaign_content.id if campaign_content else None,
        reviewed_by=user.id,
        overall_score=score,
        reviewed_text=text,
        issues=normalized_issues,
        suggestions=[str(item) for item in suggestions[:20]],
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return {
        "id": review.id,
        "content_id": content.id,
        "campaign_content_id": campaign_content.id if campaign_content else None,
        "overall_score": review.overall_score,
        "issues": review.issues,
        "suggestions": review.suggestions,
        "can_approve": not any(issue["critical"] for issue in review.issues),
        "created_at": review.created_at,
    }


@router.post("/generate")
def generate(
    data: GenerateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    content, sms_shortened = _generate(db, data, user)
    return {
        "id": content.id,
        "message": content.output,
        "character_count": len(content.output),
        "sms_shortened": sms_shortened,
        "channel": content.channel,
        "created_at": content.created_at,
    }


@router.get("/history")
def generation_history(
    limit: int = 30,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    query = db.query(GeneratedContent).filter(
        GeneratedContent.created_by == user.id,
        GeneratedContent.is_archived.is_(False),
    )
    maximum = min(max(limit, 1), 100)
    records = []
    seen_titles = set()
    for item in query.order_by(
        GeneratedContent.created_at.desc(), GeneratedContent.id.desc()
    ).all():
        title_key = (item.campaign_id, _title_key(item.topic))
        if title_key in seen_titles:
            continue
        seen_titles.add(title_key)
        records.append(item)
        if len(records) >= maximum:
            break
    campaign_ids = {item.campaign_id for item in records if item.campaign_id is not None}
    campaign_titles = {
        item.id: item.title
        for item in db.query(Campaign).filter(Campaign.id.in_(campaign_ids)).all()
    } if campaign_ids else {}
    return [
        {
            "id": item.id,
            "campaign_id": item.campaign_id,
            "campaign_title": campaign_titles.get(item.campaign_id),
            "campaign_type": item.campaign_type,
            "title": _normalize_title(item.topic),
            "topic": _normalize_title(item.topic),
            "channel": item.channel,
            "message": item.output,
            "status": item.status,
            "created_at": item.created_at,
        }
        for item in records
    ]


@router.delete("/history/{content_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_generation(
    content_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    content = db.query(GeneratedContent).filter(
        GeneratedContent.id == content_id,
        GeneratedContent.is_archived.is_(False),
    ).first()
    if content is None:
        raise HTTPException(status_code=404, detail="Generated content not found.")
    if content.created_by != user.id:
        raise HTTPException(status_code=403, detail="You cannot remove this generation.")
    content.is_archived = True
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/history/{content_id}")
def update_history_title(
    content_id: int,
    data: HistoryTitleUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    content = db.query(GeneratedContent).filter(
        GeneratedContent.id == content_id,
        GeneratedContent.is_archived.is_(False),
    ).first()
    if content is None:
        raise HTTPException(status_code=404, detail="Generated content not found.")
    if content.created_by != user.id:
        raise HTTPException(status_code=403, detail="You cannot edit this history item.")

    title = _normalize_title(data.title)
    matching_titles = db.query(GeneratedContent).filter(
        GeneratedContent.created_by == user.id,
        GeneratedContent.campaign_id == content.campaign_id,
        GeneratedContent.is_archived.is_(False),
        GeneratedContent.id != content.id,
    ).all()
    if any(_title_key(item.topic) == _title_key(title) for item in matching_titles):
        raise HTTPException(
            status_code=409,
            detail="A history item with this title already exists for the campaign.",
        )
    content.topic = title
    db.commit()
    return {"id": content.id, "title": content.topic}


@router.post("/translate")
def translate(
    data: TranslateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    record = _make_translation(
        db,
        text=data.text,
        source_language=data.source_language,
        target_language=data.target_language,
        campaign_id=data.campaign_id,
        message_id=data.message_id,
        user=user,
        force_refresh=data.force_refresh,
    )
    return {
        "id": record.id,
        "source_language": record.source_language,
        "target_language": record.target_language,
        "text": record.translated_text,
        "status": record.status,
    }


@router.post("/translate/bulk")
def translate_bulk(
    data: BulkTranslateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    results = []
    for language in dict.fromkeys(data.target_languages):
        record = _make_translation(
            db,
            text=data.text,
            source_language=data.source_language,
            target_language=language,
            campaign_id=data.campaign_id,
            message_id=data.message_id,
            user=user,
            force_refresh=data.force_refresh,
        )
        results.append(
            {
                "id": record.id,
                "language": record.target_language,
                "text": record.translated_text,
                "status": record.status,
            }
        )
    return {"translations": results}


@router.put("/translations/{translation_id}")
def edit_translation(
    translation_id: int,
    data: TranslationUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    translation = db.query(ContentTranslation).filter(
        ContentTranslation.id == translation_id
    ).first()
    if translation is None:
        raise HTTPException(status_code=404, detail="Translation not found.")
    if translation.created_by != user.id and user.role.name.lower() != "admin":
        raise HTTPException(status_code=403, detail="You cannot edit this translation.")
    translation.translated_text = data.text
    translation.status = "Reviewed"
    db.commit()
    db.refresh(translation)
    return {
        "id": translation.id,
        "language": translation.target_language,
        "text": translation.translated_text,
        "status": translation.status,
    }


@router.patch("/translations/{translation_id}/status")
def set_translation_status(
    translation_id: int,
    data: dict[str, str],
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    translation = db.query(ContentTranslation).filter(
        ContentTranslation.id == translation_id
    ).first()
    if translation is None:
        raise HTTPException(status_code=404, detail="Translation not found.")
    if translation.created_by != user.id and user.role.name.lower() != "admin":
        raise HTTPException(status_code=403, detail="You cannot update this translation.")
    status_value = data.get("status")
    if status_value not in {"Reviewed", "Approved"}:
        raise HTTPException(status_code=422, detail="Status must be Reviewed or Approved.")
    translation.status = status_value
    db.commit()
    return {"id": translation.id, "status": translation.status}


@router.post("/detect-language")
def detect_language(
    payload: dict[str, str],
    user: User = Depends(ai_user),
):
    text = payload.get("text", "").strip()
    if not text or len(text) > 10000:
        raise HTTPException(status_code=422, detail="Text is required (maximum 10,000 characters).")
    detected = generate_text(
        "Identify the primary language of this text. Reply with only the language "
        f"name in English.\n\n{text}"
    ).strip()
    return {"language": detected[:40]}


@router.post("/personalize")
def personalize(
    data: PersonalizeRequest,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    recipient = {
        key: value
        for key, value in data.recipient.items()
        if key in {"name", "age", "occupation", "city", "language", "role"}
    }
    result = _personalize_text(data.base_message, recipient)
    if data.mode == "ai":
        result = generate_text(
            "Adapt this public-service message for the recipient profile. Keep "
            "the original facts, instructions, and meaning; use respectful, "
            "plain language; preserve any [Name] or [City] placeholder whose "
            "recipient value is missing; do not invent details. Return only the message.\n"
            f"Recipient profile: {json.dumps(recipient, ensure_ascii=False)}\n"
            f"Message:\n{result}"
        )
    language = _normalize_language(
        data.language or str(recipient.get("language") or "English")
    )
    if language != "English":
        if language not in SUPPORTED_LANGUAGES:
            raise HTTPException(status_code=422, detail="Unsupported target language.")
        result = _make_translation(
            db,
            text=result,
            source_language="English",
            target_language=language,
            user=user,
        ).translated_text
    return {
        "message": _sms_length_limit(result, data.channel),
        "language": language,
        "channel": data.channel,
    }


@router.post("/personalize/variants")
def generate_variants(
    data: VariantRequest,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    _ensure_campaign(db, data.campaign_id)
    variants = []
    for segment in dict.fromkeys(data.segments):
        if not segment.strip():
            continue
        text = generate_text(
            "Rewrite the base public-service message for the audience segment "
            "below. Keep its factual details and practical call to action. Do "
            "not invent information. Preserve [Name] and [City] exactly, including "
            "square brackets. Return only the message.\n"
            f"Segment: {segment}\nLanguage: {data.language}\n"
            f"Base message:\n{data.base_message}"
        )
        text = _ensure_required_placeholders(text.strip())
        variant = ContentVariant(
            campaign_id=data.campaign_id,
            created_by=user.id,
            segment=segment[:120],
            language=data.language[:40],
            text=text,
        )
        db.add(variant)
        db.flush()
        variants.append(
            {
                "id": variant.id,
                "segment": variant.segment,
                "language": variant.language,
                "text": variant.text,
            }
        )
    db.commit()
    return {"variants": variants}


@router.put("/variants/{variant_id}")
def update_variant(
    variant_id: int,
    data: VariantUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    variant = db.query(ContentVariant).filter(ContentVariant.id == variant_id).first()
    if variant is None:
        raise HTTPException(status_code=404, detail="Content variant not found.")
    if variant.created_by != user.id and user.role.name.lower() != "admin":
        raise HTTPException(status_code=403, detail="You cannot edit this variant.")
    variant.text = data.text
    db.commit()
    db.refresh(variant)
    return {"id": variant.id, "segment": variant.segment, "text": variant.text}


@router.post("/personalize/preview")
def personalize_preview(
    data: PreviewRequest,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    message = data.base_message
    campaign_id = None
    if data.variant_id is not None:
        variant = db.query(ContentVariant).filter(
            ContentVariant.id == data.variant_id
        ).first()
        if variant is None:
            raise HTTPException(status_code=404, detail="Content variant not found.")
        if variant.created_by != user.id and user.role.name.lower() != "admin":
            raise HTTPException(status_code=403, detail="You cannot preview this variant.")
        message = variant.text
        campaign_id = variant.campaign_id
    if not message:
        raise HTTPException(status_code=422, detail="Provide a variant_id or base_message.")
    message = _personalize_text(
        message, data.recipient.model_dump(exclude_none=True)
    )
    translated = None
    language = _normalize_language(data.recipient.language)
    if language in SUPPORTED_LANGUAGES:
        translation = _make_translation(
            db,
            text=message,
            source_language="English",
            target_language=language,
            user=user,
            campaign_id=campaign_id,
        )
        message = translation.translated_text
        translated = language
    return {
        "message": _sms_length_limit(message, data.channel),
        "language": translated or data.recipient.language,
        "channel": data.channel,
    }


@router.post("/analyze-tone")
def analyze_tone(
    data: ToneRequest,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    if data.content_id is not None and not db.query(GeneratedContent.id).filter(
        GeneratedContent.id == data.content_id
    ).first():
        raise HTTPException(status_code=404, detail="Generated content not found.")
    return _analyze_tone(
        db, data.text, data.campaign_type, data.channel, data.content_id, user
    )


@router.post("/improve-tone")
def improve_tone(
    data: ImproveToneRequest,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    tone_instruction = {
        "formal": "more formal",
        "friendly": "friendlier and warmer",
        "shorter": "shorter without losing key details",
        "urgent": "more urgent but calm and factual",
        "suggestion": data.instruction or "clearer and more suitable for its audience",
    }[data.target_tone]
    improved = generate_text(
        f"Rewrite this public-service message to be {tone_instruction}. Preserve "
        "all facts, [Name] and [City] placeholders, dates, links, and instructions; "
        f"do not invent details. Return only the rewritten message.\n\n{data.text}"
    ).strip()
    improved = _ensure_required_placeholders(improved)
    improved = _sms_length_limit(improved, data.channel)
    if data.content_id is not None:
        content = db.query(GeneratedContent).filter(
            GeneratedContent.id == data.content_id
        ).first()
        if content is None:
            raise HTTPException(status_code=404, detail="Generated content not found.")
    analysis = _analyze_tone(
        db, data.text, data.campaign_type, data.channel, data.content_id, user
    )
    saved = db.query(ToneAnalysis).filter(ToneAnalysis.id == analysis["id"]).first()
    saved.improved_text = improved
    db.commit()
    return {"original": data.text, "improved": improved, "analysis": analysis}


@router.post("/review")
def review(
    data: ReviewRequest,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    return _review_content(
        db,
        text=data.text,
        channel=data.channel,
        campaign_id=data.campaign_id,
        content_id=data.content_id,
        campaign_content_id=data.campaign_content_id,
        user=user,
    )


@router.post("/review/fix")
def fix_review_issues(
    data: ReviewFixRequest,
    user: User = Depends(ai_user),
):
    channel_limit = 160 if data.channel == "SMS" else None
    prompt = (
        "Rewrite the supplied message to resolve the selected review issues. "
        "Return only the complete, corrected, ready-to-send message. Never return "
        "editing directions, advice, labels, bullets, explanations, or quoted "
        "instructions. The review issue descriptions are editing criteria, not "
        "text to copy into the message. Preserve all established facts, dates, "
        "times, locations, links, and every existing personalization placeholder "
        "exactly. Do not invent phone numbers, URLs, dates, times, locations, or "
        "other details. If a missing detail is essential, use a concise bracketed "
        "placeholder such as [Contact number] rather than an instruction. Write "
        "natural, grammatical message copy.\n"
        f"Channel: {data.channel}\n"
        + (
            f"Strict maximum length: {channel_limit} characters including spaces "
            "and placeholders. Count the entire final message and shorten or "
            "rewrite until it fits; no exceptions.\n"
            if channel_limit
            else "Match the normal length and style for this channel.\n"
        )
        + "Selected review issues:\n"
        + "\n".join(f"- {issue}" for issue in data.issues)
        + f"\n\nOriginal message:\n{data.text}"
    )
    fixed_text = generate_text(prompt).strip().strip('"')
    if not fixed_text:
        raise HTTPException(
            status_code=502,
            detail="The AI did not return corrected message text. Please retry.",
        )
    instruction_phrases = (
        "replace the instruction",
        "include the specific date",
        "state the time clearly",
        "replace with an actual phone number",
        "add an actual phone number",
        "insert an actual phone number",
    )
    if any(phrase in fixed_text.casefold() for phrase in instruction_phrases):
        raise HTTPException(
            status_code=502,
            detail="The AI returned editing instructions instead of message copy. Please retry.",
        )
    if channel_limit and len(fixed_text) > channel_limit:
        raise HTTPException(
            status_code=422,
            detail=(
                f"The suggested rewrite is {len(fixed_text)} characters, exceeding "
                f"the {channel_limit}-character SMS limit. Try fixing fewer issues."
            ),
        )
    for placeholder in ("[Name]", "[City]"):
        if placeholder in data.text and placeholder not in fixed_text:
            raise HTTPException(
                status_code=502,
                detail=f"The suggested rewrite did not preserve {placeholder}. Please retry.",
            )
    return {"message": fixed_text, "character_count": len(fixed_text)}


@router.get("/compliance-rules")
def list_compliance_rules(
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin")),
):
    return db.query(ComplianceRule).order_by(ComplianceRule.created_at.desc()).all()


@router.post("/compliance-rules", status_code=status.HTTP_201_CREATED)
def create_compliance_rule(
    data: ComplianceRuleCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin")),
):
    rule = ComplianceRule(created_by=user.id, **data.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.put("/compliance-rules/{rule_id}")
def update_compliance_rule(
    rule_id: int,
    data: ComplianceRuleUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin")),
):
    rule = db.query(ComplianceRule).filter(ComplianceRule.id == rule_id).first()
    if rule is None:
        raise HTTPException(status_code=404, detail="Compliance rule not found.")
    updates = data.model_dump(exclude_unset=True)
    rule_type = updates.get("rule_type", rule.rule_type)
    rule_value = updates.get("value", rule.value)
    if rule_type == "max_length":
        try:
            if int(rule_value) < 1:
                raise ValueError
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail="Maximum length must be a positive integer.",
            ) from exc
    for field, value in updates.items():
        setattr(rule, field, value)
    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/compliance-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_compliance_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin")),
):
    rule = db.query(ComplianceRule).filter(ComplianceRule.id == rule_id).first()
    if rule is None:
        raise HTTPException(status_code=404, detail="Compliance rule not found.")
    db.delete(rule)
    db.commit()


def _content_for_workflow(db: Session, content_id: int) -> GeneratedContent:
    content = db.query(GeneratedContent).filter(
        GeneratedContent.id == content_id
    ).first()
    if content is None:
        raise HTTPException(status_code=404, detail="Generated content not found.")
    return content


def _campaign_content_for_workflow(
    db: Session, campaign_content_id: int
) -> CampaignContent:
    content = db.query(CampaignContent).filter(
        CampaignContent.id == campaign_content_id
    ).first()
    if content is None:
        raise HTTPException(status_code=404, detail="Campaign content not found.")
    if content.generated_content_id is None:
        raise HTTPException(
            status_code=409,
            detail="Campaign content is not linked to its source generation.",
        )
    return content


@router.put("/campaign-content/{campaign_content_id}")
def update_campaign_content(
    campaign_content_id: int,
    data: ContentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    content = _campaign_content_for_workflow(db, campaign_content_id)
    if content.created_by != user.id and user.role.name.lower() not in {
        "admin",
        "campaign manager",
    }:
        raise HTTPException(status_code=403, detail="You cannot edit this content.")
    if content.status == "Approved":
        raise HTTPException(status_code=409, detail="Approved content cannot be edited.")
    content.text = data.message
    content.status = "Draft"
    if content.language == "English" and content.segment == "All":
        generated = db.query(GeneratedContent).filter(
            GeneratedContent.id == content.generated_content_id
        ).first()
        if generated:
            generated.output = data.message
            generated.status = "Draft"
    db.commit()
    db.refresh(content)
    return {"id": content.id, "text": content.text, "status": content.status}


@router.post(
    "/campaign-content/{campaign_content_id}/revision",
    status_code=status.HTTP_201_CREATED,
)
def create_campaign_content_revision(
    campaign_content_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    source = _campaign_content_for_workflow(db, campaign_content_id)
    if source.created_by != user.id and user.role.name.lower() not in {
        "admin",
        "campaign manager",
    }:
        raise HTTPException(
            status_code=403,
            detail="You cannot create a revision of this content.",
        )
    generated = _content_for_workflow(db, source.generated_content_id)
    revision = GeneratedContent(
        campaign_id=generated.campaign_id,
        created_by=user.id,
        campaign_type=generated.campaign_type,
        topic=generated.topic,
        channel=generated.channel,
        prompt=generated.prompt,
        output=generated.output,
        status="Draft",
    )
    db.add(revision)
    db.flush()
    revision_content = CampaignContent(
        campaign_id=source.campaign_id,
        generated_content_id=revision.id,
        created_by=user.id,
        language=source.language,
        segment=source.segment,
        channel=source.channel,
        text=source.text,
        status="Draft",
    )
    db.add(revision_content)
    db.commit()
    db.refresh(revision_content)
    return {
        "id": revision_content.id,
        "generated_content_id": revision.id,
        "language": revision_content.language,
        "segment": revision_content.segment,
        "channel": revision_content.channel,
        "text": revision_content.text,
        "status": revision_content.status,
    }


@router.put("/content/{content_id}")
def update_content(
    content_id: int,
    data: ContentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    content = _content_for_workflow(db, content_id)
    if content.created_by != user.id and user.role.name.lower() not in {
        "admin",
        "campaign manager",
    }:
        raise HTTPException(status_code=403, detail="You cannot edit this content.")
    if content.status == "Approved":
        raise HTTPException(status_code=409, detail="Approved content cannot be edited.")
    content.output = data.message
    content.status = "Draft"
    db.query(CampaignContent).filter(
        CampaignContent.generated_content_id == content.id,
        CampaignContent.language == "English",
        CampaignContent.segment == "All",
    ).update({"text": data.message, "status": "Draft"})
    db.commit()
    db.refresh(content)
    return {"id": content.id, "message": content.output, "status": content.status}


@router.post("/content/{content_id}/revision", status_code=status.HTTP_201_CREATED)
def create_content_revision(
    content_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    source = _content_for_workflow(db, content_id)
    if source.created_by != user.id and user.role.name.lower() not in {
        "admin",
        "campaign manager",
    }:
        raise HTTPException(status_code=403, detail="You cannot create a revision of this content.")
    revision = GeneratedContent(
        campaign_id=source.campaign_id,
        created_by=user.id,
        campaign_type=source.campaign_type,
        topic=source.topic,
        channel=source.channel,
        prompt=source.prompt,
        output=source.output,
        status="Draft",
    )
    db.add(revision)
    db.commit()
    db.refresh(revision)
    return {
        "id": revision.id,
        "campaign_id": revision.campaign_id,
        "campaign_type": revision.campaign_type,
        "topic": revision.topic,
        "channel": revision.channel,
        "message": revision.output,
        "status": revision.status,
        "created_at": revision.created_at,
    }


@router.post("/content/{content_id}/save-template", status_code=status.HTTP_201_CREATED)
def save_content_as_template(
    content_id: int,
    data: SaveTemplateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    content = _content_for_workflow(db, content_id)
    if content.created_by != user.id and user.role.name.lower() not in {
        "admin",
        "campaign manager",
    }:
        raise HTTPException(status_code=403, detail="You cannot save this content.")
    template_types = {
        "awareness": "Awareness",
        "emergency alert": "Emergency Alert",
        "education": "Educational",
        "educational": "Educational",
        "announcement": "Organizational Announcement",
        "organizational announcement": "Organizational Announcement",
    }
    template_type = template_types.get(content.campaign_type.strip().lower())
    if template_type is None:
        raise HTTPException(
            status_code=422,
            detail="This campaign type cannot be saved as a template.",
        )
    template = Template(
        name=data.name,
        template_type=template_type,
        content=content.output,
        category="AI Generated",
        tags=["AI Generated"],
        language="English",
        created_by=user.id,
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return {"id": template.id, "name": template.name}


@router.post("/content/{content_id}/submit")
def submit_for_review(
    content_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    content = _content_for_workflow(db, content_id)
    if content.created_by != user.id and user.role.name.lower() not in {"admin", "campaign manager"}:
        raise HTTPException(status_code=403, detail="You cannot submit this content.")
    if content.status == "In Review":
        return {"content_id": content.id, "status": content.status}
    if content.status == "Approved":
        raise HTTPException(status_code=409, detail="This content is already approved.")
    latest_review = (
        db.query(ContentReview)
        .filter(ContentReview.content_id == content_id)
        .filter(ContentReview.campaign_content_id.is_(None))
        .order_by(ContentReview.created_at.desc())
        .first()
    )
    if latest_review is None or latest_review.reviewed_text != content.output:
        raise HTTPException(
            status_code=409,
            detail="Run AI review on the current version before submitting it.",
        )
    if any(issue.get("critical", False) for issue in latest_review.issues):
        raise HTTPException(
            status_code=409,
            detail="Fix critical review issues and run the review again before submitting.",
        )
    content.status = "In Review"
    db.add(
        ApprovalAudit(
            content_id=content.id,
            actor_id=user.id,
            action="Submitted",
            comment=None,
        )
    )
    db.commit()
    return {"content_id": content.id, "status": content.status}


@router.post("/content/{content_id}/approve")
def approve_content(
    content_id: int,
    data: ApprovalRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin", "Campaign Manager")),
):
    content = _content_for_workflow(db, content_id)
    latest_review = (
        db.query(ContentReview)
        .filter(ContentReview.content_id == content_id)
        .filter(ContentReview.campaign_content_id.is_(None))
        .order_by(ContentReview.created_at.desc())
        .first()
    )
    if latest_review is None:
        raise HTTPException(status_code=409, detail="Run AI review before approval.")
    if latest_review.reviewed_text != content.output:
        raise HTTPException(
            status_code=409,
            detail="Content changed after its last review. Run AI review again before approval.",
        )
    if content.status != "In Review":
        raise HTTPException(
            status_code=409,
            detail="Submit the reviewed content for approval first.",
        )
    if any(issue.get("critical", False) for issue in latest_review.issues):
        raise HTTPException(
            status_code=409,
            detail="This content has critical review issues and cannot be approved.",
        )
    content.status = "Approved"
    if content.campaign_id is not None:
        campaign_content = (
            db.query(CampaignContent)
            .filter(
                CampaignContent.generated_content_id == content.id,
                CampaignContent.campaign_id == content.campaign_id,
                CampaignContent.language == "English",
                CampaignContent.segment == "All",
                CampaignContent.channel == content.channel,
                CampaignContent.text == content.output,
            )
            .order_by(CampaignContent.id.desc())
            .first()
        )
        if campaign_content is None:
            campaign_content = CampaignContent(
                campaign_id=content.campaign_id,
                generated_content_id=content.id,
                created_by=content.created_by,
                language="English",
                segment="All",
                channel=content.channel,
                text=content.output,
                status="Approved",
            )
            db.add(campaign_content)
        else:
            campaign_content.status = "Approved"
    db.add(
        ApprovalAudit(
            content_id=content.id,
            actor_id=user.id,
            action="Approved",
            comment=data.comment,
        )
    )
    db.commit()
    return {"content_id": content.id, "status": content.status}


@router.post("/content/{content_id}/reject")
def reject_content(
    content_id: int,
    data: ApprovalRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin", "Campaign Manager")),
):
    content = _content_for_workflow(db, content_id)
    if content.status != "In Review":
        raise HTTPException(
            status_code=409,
            detail="Submit this content for review before rejecting it.",
        )
    content.status = "Rejected"
    db.query(CampaignContent).filter(
        CampaignContent.generated_content_id == content.id,
        CampaignContent.language == "English",
        CampaignContent.segment == "All",
        CampaignContent.text == content.output,
    ).update({"status": "Rejected"})
    db.add(
        ApprovalAudit(
            content_id=content.id,
            actor_id=user.id,
            action="Rejected",
            comment=data.comment,
        )
    )
    db.commit()
    return {"content_id": content.id, "status": content.status}


@router.get("/content/{content_id}/history")
def content_approval_history(
    content_id: int,
    campaign_content_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    content = _content_for_workflow(db, content_id)
    if content.created_by != user.id and user.role.name.lower() not in {
        "admin",
        "campaign manager",
    }:
        raise HTTPException(status_code=403, detail="You cannot view this history.")
    audit_query = db.query(ApprovalAudit).filter(ApprovalAudit.content_id == content_id)
    if campaign_content_id is not None:
        audit_query = audit_query.filter(
            ApprovalAudit.campaign_content_id == campaign_content_id
        )
    audits = audit_query.order_by(ApprovalAudit.created_at.desc()).all()
    return [
        {
            "action": item.action,
            "actor_id": item.actor_id,
            "campaign_content_id": item.campaign_content_id,
            "comment": item.comment,
            "created_at": item.created_at,
        }
        for item in audits
    ]


@router.post("/campaign-content/{campaign_content_id}/submit")
def submit_campaign_content(
    campaign_content_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    content = _campaign_content_for_workflow(db, campaign_content_id)
    if content.created_by != user.id and user.role.name.lower() not in {
        "admin",
        "campaign manager",
    }:
        raise HTTPException(status_code=403, detail="You cannot submit this content.")
    if content.status == "In Review":
        return {"campaign_content_id": content.id, "status": content.status}
    if content.status == "Approved":
        raise HTTPException(status_code=409, detail="This content is already approved.")
    latest_review = (
        db.query(ContentReview)
        .filter(ContentReview.campaign_content_id == campaign_content_id)
        .order_by(ContentReview.created_at.desc())
        .first()
    )
    if latest_review is None or latest_review.reviewed_text != content.text:
        raise HTTPException(
            status_code=409,
            detail="Run AI review on this content before submitting it.",
        )
    if any(issue.get("critical", False) for issue in latest_review.issues):
        raise HTTPException(
            status_code=409,
            detail="Fix critical review issues and run the review again before submitting.",
        )
    content.status = "In Review"
    db.add(
        ApprovalAudit(
            content_id=content.generated_content_id,
            campaign_content_id=content.id,
            actor_id=user.id,
            action="Submitted",
        )
    )
    db.commit()
    return {"campaign_content_id": content.id, "status": content.status}


@router.post("/campaign-content/{campaign_content_id}/approve")
def approve_campaign_content(
    campaign_content_id: int,
    data: ApprovalRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin", "Campaign Manager")),
):
    content = _campaign_content_for_workflow(db, campaign_content_id)
    latest_review = (
        db.query(ContentReview)
        .filter(ContentReview.campaign_content_id == campaign_content_id)
        .order_by(ContentReview.created_at.desc())
        .first()
    )
    if latest_review is None or latest_review.reviewed_text != content.text:
        raise HTTPException(
            status_code=409,
            detail="Run AI review on the current version before approval.",
        )
    if content.status != "In Review":
        raise HTTPException(status_code=409, detail="Submit this content for review first.")
    if any(issue.get("critical", False) for issue in latest_review.issues):
        raise HTTPException(
            status_code=409,
            detail="This content has critical review issues and cannot be approved.",
        )
    content.status = "Approved"
    siblings = db.query(CampaignContent).filter(
        CampaignContent.generated_content_id == content.generated_content_id
    ).all()
    if siblings and all(item.status == "Approved" for item in siblings):
        generated = db.query(GeneratedContent).filter(
            GeneratedContent.id == content.generated_content_id
        ).first()
        if generated:
            generated.status = "Approved"
    db.add(
        ApprovalAudit(
            content_id=content.generated_content_id,
            campaign_content_id=content.id,
            actor_id=user.id,
            action="Approved",
            comment=data.comment,
        )
    )
    db.commit()
    return {"campaign_content_id": content.id, "status": content.status}


@router.post("/campaign-content/{campaign_content_id}/reject")
def reject_campaign_content(
    campaign_content_id: int,
    data: ApprovalRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("Admin", "Campaign Manager")),
):
    content = _campaign_content_for_workflow(db, campaign_content_id)
    if content.status != "In Review":
        raise HTTPException(
            status_code=409,
            detail="Submit this content for review before rejecting it.",
        )
    content.status = "Rejected"
    db.add(
        ApprovalAudit(
            content_id=content.generated_content_id,
            campaign_content_id=content.id,
            actor_id=user.id,
            action="Rejected",
            comment=data.comment,
        )
    )
    db.commit()
    return {"campaign_content_id": content.id, "status": content.status}


@router.get("/health")
@router.get("/usage")
def usage_status():
    from app.core.config import settings
    from app.services.llm_client import get_request_count, selected_provider

    configured = bool(
        settings.GEMINI_API_KEY if selected_provider() == "gemini"
        else settings.GROQ_API_KEY
    )
    return {
        "status": "configured" if configured else "not_configured",
        "provider": selected_provider(),
        "requests": get_request_count(),
        "rate_limit_per_minute": settings.AI_RATE_LIMIT_PER_MINUTE,
    }


@pipeline_router.post("/{campaign_id}/content/pipeline")
def run_content_pipeline(
    campaign_id: int,
    data: PipelineRequest,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    campaign = _ensure_campaign(db, campaign_id)
    generate_request = GenerateRequest(
        campaign_type=data.campaign_type,
        topic=data.topic,
        audience=data.audience,
        tone=data.tone,
        length=data.length,
        channel=data.channel,
        key_points=data.key_points,
        campaign_id=campaign_id,
    )
    generated, sms_shortened = _generate(db, generate_request, user, campaign_id)
    stored_contents = [
        CampaignContent(
            campaign_id=campaign_id,
            generated_content_id=generated.id,
            created_by=user.id,
            language="English",
            segment="All",
            channel=data.channel,
            text=generated.output,
            status="Draft",
        )
    ]
    translations = []
    for language in dict.fromkeys(data.target_languages):
        translated = _make_translation(
            db,
            text=generated.output,
            source_language="English",
            target_language=language,
            campaign_id=campaign_id,
            user=user,
        )
        translations.append(
            {
                "id": translated.id,
                "language": translated.target_language,
                "text": translated.translated_text,
                "status": translated.status,
            }
        )
        stored_contents.append(
            CampaignContent(
                campaign_id=campaign_id,
                generated_content_id=generated.id,
                created_by=user.id,
                language=translated.target_language,
                segment="All",
                channel=data.channel,
                text=translated.translated_text,
                status="Draft",
            )
        )

    variants = []
    for segment in dict.fromkeys(data.segments):
        if not segment.strip():
            continue
        variant_text = generate_text(
            "Adapt this public-service message to the audience segment. Keep "
            "facts and instructions accurate, preserve [Name] and [City] exactly, "
            "do not invent details, and return only the message. "
            f"Segment: {segment}\nLanguage: {data.language}\n"
            f"Message:\n{generated.output}"
        )
        variant_text = _ensure_required_placeholders(variant_text.strip())
        variant = ContentVariant(
            campaign_id=campaign_id,
            created_by=user.id,
            segment=segment[:120],
            language="English",
            text=variant_text,
        )
        db.add(variant)
        db.flush()
        variants.append(
            {
                "id": variant.id,
                "segment": variant.segment,
                "language": variant.language,
                "text": variant.text,
            }
        )
        stored_contents.append(
            CampaignContent(
                campaign_id=campaign_id,
                generated_content_id=generated.id,
                created_by=user.id,
                language="English",
                segment=variant.segment,
                channel=data.channel,
                text=variant.text,
                status="Draft",
            )
        )
        for language in dict.fromkeys(data.target_languages):
            translated_variant = _make_translation(
                db,
                text=variant.text,
                source_language="English",
                target_language=language,
                campaign_id=campaign_id,
                user=user,
            )
            db.add(
                ContentVariant(
                    campaign_id=campaign_id,
                    created_by=user.id,
                    segment=variant.segment,
                    language=translated_variant.target_language,
                    text=translated_variant.translated_text,
                )
            )
            stored_contents.append(
                CampaignContent(
                    campaign_id=campaign_id,
                    generated_content_id=generated.id,
                    created_by=user.id,
                    language=translated_variant.target_language,
                    segment=variant.segment,
                    channel=data.channel,
                    text=translated_variant.translated_text,
                    status="Draft",
                )
            )

    tone = _analyze_tone(
        db, generated.output, data.campaign_type, data.channel, generated.id, user
    )
    review = _review_content(
        db,
        text=generated.output,
        channel=data.channel,
        campaign_id=campaign_id,
        content_id=generated.id,
        campaign_content_id=None,
        user=user,
    )
    existing_items = db.query(CampaignContent).filter(
        CampaignContent.generated_content_id == generated.id,
        CampaignContent.campaign_id == campaign_id,
    ).all()
    reused_ids = set()
    refreshed_contents = []
    for item in stored_contents:
        existing = next(
            (
                saved
                for saved in existing_items
                if saved.id not in reused_ids
                and saved.status != "Approved"
                and saved.language == item.language
                and saved.segment == item.segment
                and saved.channel == item.channel
            ),
            None,
        )
        if existing is not None:
            existing.text = item.text
            existing.status = item.status
            reused_ids.add(existing.id)
            refreshed_contents.append(existing)
        else:
            refreshed_contents.append(item)
    stored_contents = refreshed_contents
    for item in stored_contents:
        item.status = "Needs Changes" if not review["can_approve"] else "Draft"
        db.add(item)
    generated.status = "Needs Changes" if not review["can_approve"] else "Draft"
    db.commit()
    return {
        "campaign_id": campaign.id,
        "content_id": generated.id,
        "generated": {
            "id": generated.id,
            "message": generated.output,
            "character_count": len(generated.output),
            "sms_shortened": sms_shortened,
        },
        "translations": translations,
        "variants": variants,
        "tone": tone,
        "review": review,
        "content_items": [
            {
                "id": item.id,
                "language": item.language,
                "segment": item.segment,
                "channel": item.channel,
                "text": item.text,
                "status": item.status,
            }
            for item in stored_contents
        ],
        "status": generated.status,
    }


@pipeline_router.get("/{campaign_id}/content")
def list_campaign_content(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(ai_user),
):
    _ensure_campaign(db, campaign_id)
    records = (
        db.query(CampaignContent)
        .filter(CampaignContent.campaign_id == campaign_id)
        .order_by(CampaignContent.created_at.desc())
        .limit(200)
        .all()
    )
    return [
        {
            "id": item.id,
            "generated_content_id": item.generated_content_id,
            "language": item.language,
            "segment": item.segment,
            "channel": item.channel,
            "text": item.text,
            "status": item.status,
            "created_at": item.created_at,
        }
        for item in records
    ]
