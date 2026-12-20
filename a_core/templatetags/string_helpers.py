import html
import re
import string

from django import template
from django.utils.html import strip_tags as dj_strip_tags

register = template.Library()


@register.filter
def truncate_words_middle(value, num):
    """
    Truncate a string to ``num`` words with an ellipsis in the middle.
    Example: ``{{ value|truncate_words_middle:6 }}``
    """
    try:
        num = int(num)
        words = str(value).split()
        if len(words) <= num:
            return value
        half = num // 2
        start = words[:half]
        end = words[-half:] if num % 2 == 0 else words[-(half + 1) :]
        return " ".join(start) + " ... " + " ".join(end)
    except Exception:
        return value


@register.filter
def replace(value, args):
    """Replace old with new: ``{{ value|replace:"old,new" }}``."""
    try:
        old, new = args.split(",", 1)
        return str(value).replace(old, new)
    except Exception:
        return value


@register.filter
def startswith(value, text):
    return str(value).startswith(str(text))


@register.filter
def endswith(value, text):
    return str(value).endswith(str(text))


@register.filter
def remove(value, arg):
    return str(value).replace(str(arg), "")


@register.filter
def split(value, sep=","):
    return str(value).split(sep)


@register.filter(name="raw_text")
def raw_text(value):
    """Strip HTML/entities/emojis and normalize whitespace."""
    if not value:
        return ""
    text = html.unescape(dj_strip_tags(value))
    text = re.sub(r"[\r\n\t]+", " ", text)
    text = re.sub(r"[\U00010000-\U0010ffff]", "", text)
    allowed_chars = (
        string.ascii_letters
        + string.digits
        + string.punctuation
        + " "
        + "éèêëàâäôöûüùçÉÈÊËÀÂÄÔÖÛÜÙÇ"
    )
    text = "".join(ch for ch in text if ch in allowed_chars)
    return re.sub(r"\s{2,}", " ", text).strip()


@register.filter
def splitlines(value):
    return str(value).splitlines()


@register.filter
def deslugify(value):
    """Convert slugs like ``hello-world_test`` into ``hello world test``."""
    if not isinstance(value, str):
        return value
    value = re.sub(r"[-_]+", " ", value)
    return " ".join(value.split())
