from datetime import date, datetime, timedelta

from django import template
from django.utils import timezone

register = template.Library()


def _to_date(value):
    if isinstance(value, datetime):
        if timezone.is_aware(value):
            return timezone.localdate(value)
        return value.date()
    return value


@register.filter
def days_ago(value):
    """Returns the number of days ago from today (timezone-aware)."""
    if not value:
        return ""
    return (timezone.localdate() - _to_date(value)).days


@register.filter
def is_today(value):
    if not value:
        return False
    return _to_date(value) == timezone.localdate()


@register.filter
def is_yesterday(value):
    if not value:
        return False
    return _to_date(value) == timezone.localdate() - timedelta(days=1)


@register.filter
def is_this_week(value):
    if not value:
        return False
    today = timezone.localdate()
    d = _to_date(value)
    return d.isocalendar()[:2] == today.isocalendar()[:2]


@register.filter
def add_days(value, days):
    try:
        days = int(days)
        if isinstance(value, (datetime, date)):
            return value + timedelta(days=days)
    except Exception:
        return value
    return value


@register.filter
def subtract_days(value, days):
    try:
        days = int(days)
        if isinstance(value, (datetime, date)):
            return value - timedelta(days=days)
    except Exception:
        return value
    return value


@register.filter
def date_diff(value, other):
    """Returns the difference in days between two dates."""
    try:
        return (_to_date(value) - _to_date(other)).days
    except Exception:
        return ""
