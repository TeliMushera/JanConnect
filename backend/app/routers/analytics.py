import csv
from datetime import date, datetime, time, timedelta, timezone
from io import StringIO
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.database import get_db
from app.models.audience_member import AudienceMember
from app.models.audience_segment import AudienceSegment
from app.models.campaign import Campaign
from app.models.engagement_event import EngagementEvent
from app.models.feedback import Feedback
from app.models.message import Message
from app.models.segment import Segment
from app.models.user import User
from app.routers.auth import require_role
from app.services.segment_rule_engine import build_segment_query

router = APIRouter(prefix="/analytics", tags=["Analytics"])
analytics_roles = require_role("Admin", "Campaign Manager", "Communication Team")
EVENTS = ("open", "click", "reply", "participate")


def _segment_member_ids(db: Session, segment: Segment):
    try:
        dynamic_members = build_segment_query(
            db, segment.filter_rules or {}
        ).with_entities(AudienceMember.id)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Segment '{segment.name}' has invalid rules: {exc}",
        ) from exc

    legacy_members = db.query(AudienceSegment.audience_member_id).filter(
        AudienceSegment.segment_id == segment.id
    )
    return dynamic_members.union(legacy_members).statement


def _filtered_messages(
    db: Session,
    campaign_id: int | None,
    channel: str | None,
    language: str | None,
    segment_id: int | None,
    from_date: date | None,
    to_date: date | None,
):
    query = db.query(Message)
    if campaign_id is not None:
        query = query.filter(Message.campaign_id == campaign_id)
    if channel:
        query = query.filter(Message.channel.ilike(channel.strip()))
    if language:
        query = query.filter(Message.language.ilike(language.strip()))
    if segment_id is not None:
        segment = db.get(Segment, segment_id)
        if segment is None:
            raise HTTPException(status_code=404, detail="Segment not found.")
        members = _segment_member_ids(db, segment)
        query = query.filter(Message.audience_member_id.in_(members))
    if from_date:
        query = query.filter(Message.created_at >= datetime.combine(from_date, time.min))
    if to_date:
        query = query.filter(
            Message.created_at < datetime.combine(to_date + timedelta(days=1), time.min)
        )
    return query


def _event_counts(db: Session, message_ids, group_column=None):
    query = (
        db.query(
            EngagementEvent.event_type,
            func.count(func.distinct(EngagementEvent.message_id)),
        )
        .join(Message, EngagementEvent.message_id == Message.id)
        .filter(
            Message.id.in_(message_ids),
            EngagementEvent.event_type.in_(EVENTS),
        )
    )
    if group_column is not None:
        query = query.add_columns(group_column).group_by(
            group_column, EngagementEvent.event_type
        )
        return query.all()
    return dict(query.group_by(EngagementEvent.event_type).all())


def _percent(numerator: int, denominator: int) -> float:
    return round(numerator * 100 / denominator, 2) if denominator else 0


def _build_dashboard(
    db: Session,
    campaign_id: int | None,
    channel: str | None,
    language: str | None,
    segment_id: int | None,
    from_date: date | None,
    to_date: date | None,
) -> dict:
    query = _filtered_messages(
        db, campaign_id, channel, language, segment_id, from_date, to_date
    )
    message_ids = query.with_entities(Message.id).statement
    status_counts = dict(
        query.with_entities(Message.status, func.count(Message.id))
        .group_by(Message.status)
        .all()
    )
    eligible = sum(status_counts.values())
    sent = status_counts.get("Sent", 0) + status_counts.get("Delivered", 0)
    delivered = status_counts.get("Delivered", 0)
    failed = status_counts.get("Failed", 0)
    pending = status_counts.get("Queued", 0)
    audience = (
        query.with_entities(func.count(func.distinct(Message.audience_member_id)))
        .scalar()
        or 0
    )
    sent_query = query.filter(Message.status.in_(("Sent", "Delivered")))
    reach = (
        sent_query.with_entities(func.count(func.distinct(Message.audience_member_id)))
        .scalar()
        or 0
    )
    counts = _event_counts(db, message_ids)
    opens = counts.get("open", 0)
    clicks = counts.get("click", 0)
    replies = counts.get("reply", 0)
    participants = counts.get("participate", 0)

    channel_rows = (
        db.query(Message.channel, func.count(Message.id))
        .filter(Message.id.in_(message_ids), Message.status.in_(("Sent", "Delivered")))
        .group_by(Message.channel)
        .all()
    )
    language_rows = (
        db.query(Message.language, func.count(Message.id))
        .filter(Message.id.in_(message_ids), Message.status.in_(("Sent", "Delivered")))
        .group_by(Message.language)
        .all()
    )
    channel_events = _event_counts(db, message_ids, Message.channel)
    language_events = _event_counts(db, message_ids, Message.language)

    def performance(sent_rows, event_rows):
        result = {
            key: {"sent": count, "opens": 0, "clicks": 0, "replies": 0}
            for key, count in sent_rows
        }
        for event_type, count, key in event_rows:
            if key in result:
                field = {
                    "open": "opens",
                    "click": "clicks",
                    "reply": "replies",
                }.get(event_type)
                if field:
                    result[key][field] = count
        return [
            {
                "name": key,
                **values,
                "open_rate": _percent(values["opens"], values["sent"]),
                "click_rate": _percent(values["clicks"], values["sent"]),
            }
            for key, values in sorted(result.items())
        ]

    campaign_ids = [
        campaign_id_value
        for (campaign_id_value,) in query.with_entities(Message.campaign_id).distinct().all()
    ]
    campaign_names = {
        row.id: row.title
        for row in db.query(Campaign.id, Campaign.title)
        .filter(Campaign.id.in_(campaign_ids or [-1]))
        .all()
    }
    campaign_sent = dict(
        db.query(Message.campaign_id, func.count(Message.id))
        .filter(
            Message.id.in_(message_ids),
            Message.status.in_(("Sent", "Delivered")),
        )
        .group_by(Message.campaign_id)
        .all()
    )
    campaign_opens = dict(
        db.query(
            EngagementEvent.campaign_id,
            func.count(func.distinct(EngagementEvent.message_id)),
        )
        .filter(
            EngagementEvent.message_id.in_(message_ids),
            EngagementEvent.event_type == "open",
        )
        .group_by(EngagementEvent.campaign_id)
        .all()
    )
    campaign_performance = [
        {
            "id": item_id,
            "title": campaign_names.get(item_id, f"Campaign {item_id}"),
            "sent": count,
            "opens": campaign_opens.get(item_id, 0),
            "open_rate": _percent(campaign_opens.get(item_id, 0), count),
        }
        for item_id, count in campaign_sent.items()
        if count
    ]
    campaign_performance.sort(key=lambda item: (-item["open_rate"], -item["sent"]))

    trend_rows = (
        db.query(
            func.date(EngagementEvent.created_at),
            EngagementEvent.event_type,
            func.count(func.distinct(EngagementEvent.message_id)),
        )
        .filter(
            EngagementEvent.message_id.in_(message_ids),
            EngagementEvent.event_type.in_(("open", "click", "reply")),
        )
        .group_by(func.date(EngagementEvent.created_at), EngagementEvent.event_type)
        .order_by(func.date(EngagementEvent.created_at))
        .all()
    )
    trends = {}
    for event_date, event_type, count in trend_rows:
        trends.setdefault(str(event_date), {"date": str(event_date), "opens": 0, "clicks": 0, "replies": 0})
        trends[str(event_date)][{"open": "opens", "click": "clicks", "reply": "replies"}[event_type]] = count

    sentiment_rows = (
        db.query(Feedback.sentiment, func.count(Feedback.id))
        .join(Message, Feedback.message_id == Message.id)
        .filter(Message.id.in_(message_ids))
        .group_by(Feedback.sentiment)
        .all()
    )
    funnel = [
        {"label": "Audience represented", "value": audience},
        {"label": "Eligible delivery records", "value": eligible},
        {"label": "Sent", "value": sent},
        {"label": "Delivered", "value": delivered},
        {"label": "Opened", "value": opens},
        {"label": "Clicked", "value": clicks},
    ]

    segments = []
    for segment in db.query(Segment).order_by(Segment.id).all():
        try:
            members = _segment_member_ids(db, segment)
        except HTTPException as exc:
            segments.append(
                {
                    "id": segment.id,
                    "name": segment.name,
                    "reach": None,
                    "error": exc.detail,
                }
            )
            continue

        reach = (
            db.query(func.count(func.distinct(Message.id)))
            .filter(
                Message.id.in_(message_ids),
                Message.status.in_(("Sent", "Delivered")),
                Message.audience_member_id.in_(members),
            )
            .scalar()
            or 0
        )
        if reach:
            segments.append(
                {"id": segment.id, "name": segment.name, "reach": reach}
            )

    total_campaigns = (
        db.query(func.count(func.distinct(Message.campaign_id)))
        .filter(Message.id.in_(message_ids))
        .scalar()
        or 0
    )
    return {
        "filters": {
            "campaign_id": campaign_id,
            "channel": channel,
            "language": language,
            "segment_id": segment_id,
            "from_date": from_date,
            "to_date": to_date,
        },
        "kpis": {
            "campaigns": total_campaigns,
            "audience": audience,
            "eligible": eligible,
            "messages_sent": sent,
            "messages_delivered": delivered,
            "messages_failed": failed,
            "messages_pending": pending,
            "reach": reach,
            "open_rate": _percent(opens, sent),
            "click_rate": _percent(clicks, sent),
            "response_rate": _percent(replies, sent),
            "participation_rate": _percent(participants, sent),
        },
        "funnel": funnel,
        "events": {"opens": opens, "clicks": clicks, "replies": replies, "participation": participants},
        "trends": list(trends.values()),
        "channels": performance(channel_rows, channel_events),
        "languages": performance(language_rows, language_events),
        "segments": segments,
        "sentiment": {label: count for label, count in sentiment_rows},
        "top_campaigns": campaign_performance[:5],
        "worst_campaigns": list(reversed(campaign_performance[-5:])),
    }


def _filters(
    campaign_id: int | None = None,
    channel: str | None = None,
    language: str | None = None,
    segment_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
):
    if from_date and to_date and from_date > to_date:
        raise HTTPException(status_code=422, detail="from_date must be on or before to_date.")
    return campaign_id, channel, language, segment_id, from_date, to_date


@router.get("/dashboard")
def analytics_dashboard(
    campaign_id: int | None = None,
    channel: str | None = None,
    language: str | None = None,
    segment_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(analytics_roles),
):
    filters = _filters(campaign_id, channel, language, segment_id, from_date, to_date)
    return _build_dashboard(db, *filters)


@router.get("/insights")
def analytics_insights(
    campaign_id: int | None = None,
    channel: str | None = None,
    language: str | None = None,
    segment_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(analytics_roles),
):
    filters = _filters(campaign_id, channel, language, segment_id, from_date, to_date)
    data = _build_dashboard(db, *filters)
    return {"insights": _build_insights(data)}


def _build_insights(data: dict) -> list[str]:
    languages = [item for item in data["languages"] if item["sent"] >= 5]
    languages.sort(key=lambda item: item["open_rate"], reverse=True)
    if len(languages) < 2:
        tips = ["Send to more recipients in multiple languages to compare engagement."]
    else:
        best, lowest = languages[0], languages[-1]
        difference = round(best["open_rate"] - lowest["open_rate"])
        tips = [
            f'{best["name"]} messages have a {difference} percentage-point higher open rate than {lowest["name"]} messages.'
        ]
    if data["kpis"]["messages_sent"] and data["kpis"]["messages_failed"]:
        failure_rate = _percent(
            data["kpis"]["messages_failed"],
            data["kpis"]["eligible"],
        )
        tips.append(
            f'{failure_rate}% of eligible delivery records failed; review provider configuration and recipient eligibility.'
        )
    if data["kpis"]["messages_sent"] and not data["events"]["opens"]:
        tips.append("No tracked opens are recorded for this filtered set yet.")
    if data["sentiment"].get("negative", 0):
        tips.append(
            f'{data["sentiment"]["negative"]} negative feedback item(s) may need review.'
        )
    return tips


@router.get("/export")
def export_analytics(
    campaign_id: int | None = None,
    channel: str | None = None,
    language: str | None = None,
    segment_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(analytics_roles),
):
    filters = _filters(campaign_id, channel, language, segment_id, from_date, to_date)
    report = _build_dashboard(db, *filters)
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Metric", "Value"])
    for key, value in report["kpis"].items():
        writer.writerow([key, value])
    writer.writerow([])
    writer.writerow(["Funnel stage", "Count"])
    writer.writerows([[item["label"], item["value"]] for item in report["funnel"]])
    writer.writerow([])
    writer.writerow(["Channel", "Sent", "Opens", "Clicks", "Replies", "Open rate", "Click rate"])
    for row in report["channels"]:
        writer.writerow([
            row["name"], row["sent"], row["opens"], row["clicks"], row["replies"],
            row["open_rate"], row["click_rate"],
        ])
    writer.writerow([])
    writer.writerow(["Language", "Sent", "Opens", "Clicks", "Replies", "Open rate", "Click rate"])
    for row in report["languages"]:
        writer.writerow([
            row["name"], row["sent"], row["opens"], row["clicks"], row["replies"],
            row["open_rate"], row["click_rate"],
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="janconnect-analytics.csv"'},
    )


@router.get("/export.pdf")
def export_analytics_pdf(
    campaign_id: int | None = None,
    channel: str | None = None,
    language: str | None = None,
    segment_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(analytics_roles),
):
    filters = _filters(campaign_id, channel, language, segment_id, from_date, to_date)
    report = _build_dashboard(db, *filters)
    campaign = db.get(Campaign, campaign_id) if campaign_id is not None else None
    if campaign_id is not None and campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Title"],
            alignment=TA_LEFT,
            textColor=colors.HexColor("#17324d"),
            fontSize=20,
            leading=24,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ReportSection",
            parent=styles["Heading2"],
            textColor=colors.HexColor("#17324d"),
            fontSize=13,
            leading=16,
            spaceBefore=10,
            spaceAfter=6,
        )
    )
    from io import BytesIO

    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=letter,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title="JanConnect Analytics Report",
        author="JanConnect",
    )
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    date_range = (
        f'{from_date.isoformat() if from_date else "All dates"} to '
        f'{to_date.isoformat() if to_date else "Present"}'
    )
    story = [
        Paragraph("JANCONNECT", styles["ReportTitle"]),
        Paragraph("Analytics report", styles["Heading1"]),
        Paragraph(f"Generated: {generated}", styles["Normal"]),
        Paragraph(f"Date range: {escape(date_range)}", styles["Normal"]),
    ]
    if campaign is not None:
        story.append(
            Paragraph(f"Campaign: {escape(campaign.title)} (ID {campaign.id})", styles["Normal"])
        )
    selected_filters = [
        f"Channel: {channel}" if channel else None,
        f"Language: {language}" if language else None,
        f"Segment ID: {segment_id}" if segment_id is not None else None,
    ]
    for selected_filter in filter(None, selected_filters):
        story.append(Paragraph(escape(selected_filter), styles["Normal"]))

    def add_table(title, rows, widths=None):
        story.append(Paragraph(escape(title), styles["ReportSection"]))
        table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf0f5")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#17324d")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5df")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("LEADING", (0, 0), (-1, -1), 11),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(table)

    def add_bar_chart(title, labels, values, color):
        if not values:
            return
        story.append(Paragraph(escape(title), styles["ReportSection"]))
        chart_height = max(1.3 * inch, (len(values) * 0.3 + 0.7) * inch)
        drawing = Drawing(7.2 * inch, chart_height)
        chart = HorizontalBarChart()
        chart.x = 1.65 * inch
        chart.y = 0.25 * inch
        chart.width = 5.2 * inch
        chart.height = chart_height - 0.45 * inch
        chart.data = [values]
        chart.categoryAxis.categoryNames = labels
        chart.categoryAxis.labels.fontName = "Helvetica"
        chart.categoryAxis.labels.fontSize = 7
        chart.categoryAxis.labels.boxAnchor = "e"
        chart.categoryAxis.labels.dx = -5
        chart.valueAxis.valueMin = 0
        chart.valueAxis.valueMax = max(1, max(values))
        chart.valueAxis.valueStep = max(1, max(values) // 4)
        chart.bars[0].fillColor = colors.HexColor(color)
        drawing.add(chart)
        story.append(drawing)

    add_table(
        "KPI summary",
        [["Metric", "Value"]]
        + [[key.replace("_", " ").title(), str(value)] for key, value in report["kpis"].items()],
    )
    story.append(
        Paragraph(
            "The audience count is the number of unique recipients represented by delivery "
            "records. Eligible records are per-recipient, per-channel messages. Skipped "
            "pre-send recipients are not persisted and therefore are not included.",
            styles["Italic"],
        )
    )
    add_table(
        "Delivery funnel",
        [["Stage", "Count"]]
        + [[item["label"], str(item["value"])] for item in report["funnel"]],
    )
    add_bar_chart(
        "Campaign open rate (%)",
        [row["title"][:42] for row in report["top_campaigns"]],
        [row["open_rate"] for row in report["top_campaigns"]],
        "#268b7d",
    )
    campaign_rows = {
        row["id"]: row
        for row in report["top_campaigns"] + report["worst_campaigns"]
    }
    add_table(
        "Campaign performance",
        [["Campaign", "Sent", "Opens", "Open rate"]]
        + [
            [Paragraph(escape(row["title"]), styles["BodyText"]), row["sent"], row["opens"], f'{row["open_rate"]}%']
            for row in campaign_rows.values()
        ],
        widths=[3.5 * inch, 0.8 * inch, 0.8 * inch, 1 * inch],
    )
    add_table(
        "Channel performance",
        [["Channel", "Sent", "Opens", "Clicks", "Replies", "Open rate", "Click rate"]]
        + [
            [row["name"], row["sent"], row["opens"], row["clicks"], row["replies"], f'{row["open_rate"]}%', f'{row["click_rate"]}%']
            for row in report["channels"]
        ],
    )
    add_bar_chart(
        "Messages sent by channel",
        [row["name"] for row in report["channels"]],
        [row["sent"] for row in report["channels"]],
        "#6253cf",
    )
    add_table(
        "Language performance",
        [["Language", "Sent", "Opens", "Clicks", "Replies", "Open rate", "Click rate"]]
        + [
            [row["name"], row["sent"], row["opens"], row["clicks"], row["replies"], f'{row["open_rate"]}%', f'{row["click_rate"]}%']
            for row in report["languages"]
        ],
    )
    add_table(
        "Audience segment performance",
        [["Segment", "Recipients reached"]]
        + [
            [
                Paragraph(escape(row["name"]), styles["BodyText"]),
                str(row["reach"]) if row["reach"] is not None else "Unavailable",
            ]
            for row in report["segments"]
        ],
    )
    add_table(
        "Feedback sentiment",
        [["Sentiment", "Feedback count"]]
        + [
            [label.title(), report["sentiment"].get(label, 0)]
            for label in ("positive", "neutral", "negative")
        ],
    )
    story.append(Paragraph("Deterministic insights", styles["ReportSection"]))
    for insight in _build_insights(report):
        story.append(Paragraph(escape(insight), styles["BodyText"]))
        story.append(Spacer(1, 4))

    def draw_page(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#cbd5df"))
        canvas.line(doc.leftMargin, 0.48 * inch, letter[0] - doc.rightMargin, 0.48 * inch)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#526477"))
        canvas.drawString(doc.leftMargin, 0.3 * inch, "JanConnect · Analytics")
        canvas.drawRightString(letter[0] - doc.rightMargin, 0.3 * inch, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    pdf = output.getvalue()
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="janconnect-analytics.pdf"'},
    )
