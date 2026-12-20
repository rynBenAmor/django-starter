import random

from django import template

register = template.Library()


@register.filter
def batch(iterable, n=1):
    """Split an iterable into chunks of size ``n``."""
    length = len(iterable)
    n = max(1, int(n))
    for ndx in range(0, length, n):
        yield iterable[ndx : min(ndx + n, length)]


@register.filter
def shuffle(value):
    try:
        result = list(value)
        random.shuffle(result)
        return result
    except Exception:
        return value


@register.filter
def unique(value):
    try:
        return list(dict.fromkeys(value))
    except Exception:
        return value


@register.filter
def length_gt(value, n):
    try:
        return len(value) > int(n)
    except Exception:
        return False


@register.filter
def length_lt(value, n):
    try:
        return len(value) < int(n)
    except Exception:
        return False


@register.filter
def pluck(queryset, attr):
    try:
        return [getattr(item, attr, None) for item in queryset]
    except Exception:
        return []


@register.filter
def exclude_none(values):
    return [v for v in values if v is not None]


@register.filter
def list_queryset(value):
    return list(value)
