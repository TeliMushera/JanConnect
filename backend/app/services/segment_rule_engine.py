
from datetime import datetime, timedelta

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.models.audience_member import AudienceMember
from app.models.message_engagement import MessageEngagement


ALLOWED_FIELDS = {
    "age": AudienceMember.age,
    "gender": AudienceMember.gender,
    "city": AudienceMember.city,
    "state": AudienceMember.state,
    "preferred_language": AudienceMember.preferred_language,
    "language": AudienceMember.preferred_language,
    "occupation": AudienceMember.occupation,
    "organization_department": AudienceMember.organization_department,
    "department": AudienceMember.organization_department,
    "hierarchy": AudienceMember.organization_department,
}

ALLOWED_OPERATORS = {
    "equals",
    "not_equals",
    "contains",
    "greater_than",
    "greater_than_or_equal",
    "less_than",
    "less_than_or_equal",
    "between",
    "in",
    "is_empty",
    "is_not_empty",
    "opened_in_last_days",
}


def build_rule_condition(field: str, operator: str, value=None):
    """Convert a segment rule into a SQLAlchemy condition."""

    if field == "engagement_history":
        if operator != "opened_in_last_days":
            raise ValueError(
                "Engagement history supports opened_in_last_days."
            )

        if (
            not isinstance(value, int)
            or isinstance(value, bool)
            or not 1 <= value <= 3650
        ):
            raise ValueError(
                "opened_in_last_days requires an integer from 1 to 3650."
            )

        cutoff = datetime.utcnow() - timedelta(days=value)

        return (
            Session.query_property
            if False
            else
            __import__("sqlalchemy").exists().where(
                and_(
                    MessageEngagement.audience_member_id
                    == AudienceMember.id,
                    MessageEngagement.opened_at >= cutoff,
                )
            )
        )

    if field not in ALLOWED_FIELDS:
        raise ValueError(f"Unsupported segment field: {field}")

    if operator not in ALLOWED_OPERATORS - {"opened_in_last_days"}:
        raise ValueError(f"Unsupported segment operator: {operator}")

    column = ALLOWED_FIELDS[field]

    if operator == "is_empty":
        return column.is_(None)

    if operator == "is_not_empty":
        return column.is_not(None)

    if operator == "equals":
        return column == value

    if operator == "not_equals":
        return column != value

    if operator == "contains":
        if not isinstance(value, str):
            raise ValueError("'contains' requires a text value.")
        return column.ilike(f"%{value}%")

    if operator == "between":
        if field != "age":
            raise ValueError("'between' is only supported for age.")

        if not isinstance(value, dict):
            raise ValueError(
                "'between' requires {'min': minimum, 'max': maximum}."
            )

        minimum = value.get("min")
        maximum = value.get("max")

        if (
            not isinstance(minimum, int)
            or isinstance(minimum, bool)
            or not isinstance(maximum, int)
            or isinstance(maximum, bool)
        ):
            raise ValueError("Age range limits must be integers.")

        if minimum > maximum:
            raise ValueError("Age range minimum cannot exceed maximum.")

        return column.between(minimum, maximum)

    if operator in {
        "greater_than",
        "greater_than_or_equal",
        "less_than",
        "less_than_or_equal",
    }:
        if field != "age":
            raise ValueError(
                f"Operator '{operator}' is only supported for age."
            )

        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(f"Operator '{operator}' requires an integer.")

        if operator == "greater_than":
            return column > value
        if operator == "greater_than_or_equal":
            return column >= value
        if operator == "less_than":
            return column < value
        return column <= value

    if operator == "in":
        if not isinstance(value, list) or not value:
            raise ValueError("'in' requires a non-empty list of values.")
        return column.in_(value)

    raise ValueError(f"Unsupported segment operator: {operator}")


def build_segment_query(db: Session, filter_rules: dict):
    """Build a query for audience members matching the supplied rules."""

    if not isinstance(filter_rules, dict):
        raise ValueError("Filter rules must be an object.")

    logic = filter_rules.get("logic", "AND")
    rules = filter_rules.get("rules", [])

    if logic not in {"AND", "OR"}:
        raise ValueError("Rule logic must be AND or OR.")

    if not isinstance(rules, list):
        raise ValueError("'rules' must be a list.")

    if len(rules) > 50:
        raise ValueError("A segment can contain at most 50 rules.")

    conditions = []

    for rule in rules:
        if not isinstance(rule, dict):
            raise ValueError("Each rule must be an object.")

        conditions.append(
            build_rule_condition(
                rule.get("field"),
                rule.get("operator"),
                rule.get("value"),
            )
        )

    query = db.query(AudienceMember)

    if conditions:
        combined_condition = (
            and_(*conditions) if logic == "AND" else or_(*conditions)
        )
        query = query.filter(combined_condition)

    return query
