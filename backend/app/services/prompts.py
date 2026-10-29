CAMPAIGN_PROMPTS = {
    "awareness": (
        "Raise awareness about the topic using accurate, accessible language. "
        "Give the audience one clear, practical action."
    ),
    "emergency alert": (
        "Give a calm, urgent, factual safety alert. State what happened or what "
        "to do, use direct instructions, and do not speculate or cause panic."
    ),
    "education": (
        "Explain the topic in plain language, correct common confusion without "
        "shaming anyone, and include practical next steps."
    ),
    "announcement": (
        "Present the announcement clearly, including relevant date, place, and "
        "participation details when supplied. Keep the tone welcoming."
    ),
}


def build_generation_prompt(
    *,
    campaign_type: str,
    topic: str,
    audience: str,
    tone: str,
    length: str,
    channel: str,
    key_points: list[str],
) -> str:
    campaign_guidance = CAMPAIGN_PROMPTS[campaign_type.lower()]
    length_guidance = (
        "Keep the message at or below 160 characters, including spaces."
        if channel.lower() == "sms"
        else "Write a complete, useful message of approximately 150 to 250 words."
        if channel.lower() == "email" or length.lower() == "email long"
        else "Keep the message concise and easy to scan."
    )
    points = "\n".join(f"- {point}" for point in key_points) or "- No additional points"
    return (
        "You write trustworthy public-service communications. Do not invent "
        "facts, dates, locations, contacts, statistics, or promises. Return only "
        "the ready-to-use message, with no preface or quotation marks. "
        "Every message must include both personalization placeholders [Name] "
        "and [City], preferably in the opening sentence. Keep the square "
        "brackets and exact capitalization so the studio can personalize them.\n\n"
        f"Campaign guidance: {campaign_guidance}\n"
        f"Topic: {topic}\n"
        f"Audience: {audience}\n"
        f"Tone: {tone}\n"
        f"Length: {length}\n"
        f"Channel: {channel}\n"
        f"Channel and length constraint: {length_guidance}\n"
        f"Key points:\n{points}"
    )


def build_translation_prompt(text: str, source_language: str, target_language: str) -> str:
    return (
        f"Translate the following public-service message from {source_language} "
        f"to {target_language}. Preserve its meaning, tone, line breaks, and every "
        "ZXQPH token exactly as written. Do not add explanations or facts. "
        "Return only the translation.\n\n"
        f"{text}"
    )
