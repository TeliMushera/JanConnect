"""Pure helpers (no database access) used when preparing campaign messages."""

import re

from app.services.channels.registry import CHANNEL_CLASSES, canonical_channel

_PLACEHOLDER = re.compile(r"\{(\w+)\}|\[(\w+)\]")


def personalize(text: str, member) -> str:
    """Fill [Name], [City], {name}, {area}... from the audience member."""
    values = {
        "name": member.name or "friend",
        "city": member.city or "your area",
        "area": member.city or "your area",
        "state": member.state or "your state",
        "language": member.preferred_language,
        "occupation": member.occupation,
        "department": member.organization_department,
    }

    def replace(match: re.Match) -> str:
        key = (match.group(1) or match.group(2)).lower()
        value = values.get(key)
        return str(value) if value else match.group(0)

    return _PLACEHOLDER.sub(replace, text)


def contact_for(member, channel: str) -> str | None:
    """The member's address for this channel (email / phone), if any."""
    value = getattr(member, CHANNEL_CLASSES[channel].recipient_field, None)
    value = (value or "").strip()
    if not value:
        return None
    if channel == "Email" and not re.fullmatch(
        r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+", value
    ):
        return None
    if channel in {"SMS", "WhatsApp"}:
        digits = re.sub(r"\D", "", value)
        if not 8 <= len(digits) <= 15:
            return None
    return value


def supported_campaign_channels(channel_names) -> list[str]:
    """Campaign channels we can actually send on, in the campaign's order."""
    result: list[str] = []
    for name in channel_names or []:
        canonical = canonical_channel(name)
        if canonical and canonical not in result:
            result.append(canonical)
    return result


def route_for_member(
    member, campaign_channels: list[str], push_available: bool = False
):
    """Pick (channel, address): the preferred channel when the campaign uses
    it and the member can be reached on it, otherwise the first campaign
    channel the member can be reached on. Returns None if unreachable."""
    preferred = canonical_channel(member.preferred_channel)
    order = ([preferred] if preferred in campaign_channels else []) + [
        channel for channel in campaign_channels if channel != preferred
    ]
    for channel in order:
        if channel == "Push" and push_available:
            return channel, f"push-member:{member.id}"
        address = contact_for(member, channel)
        if address:
            return channel, address
    return None


def pick_content(contents, language: str | None, channel: str, segment_names):
    """Choose the approved content for one recipient.

    Preference: member's language, then English; within a language a
    segment-specific variant beats the generic "All" version; within that,
    content written for the same channel beats content for another channel.
    `contents` should be ordered newest first.
    """
    languages = [language or "English"]
    if "english" not in [item.lower() for item in languages]:
        languages.append("English")
    segments = [*segment_names, "All"]

    for lang in languages:
        for segment in segments:
            matches = [
                item
                for item in contents
                if (item.language or "").lower() == lang.lower()
                and (item.segment or "").lower() == segment.lower()
            ]
            if not matches:
                continue
            same_channel = [
                item for item in matches if (item.channel or "").lower() == channel.lower()
            ]
            return (same_channel or matches)[0]
    return None