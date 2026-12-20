from django import template

from a_core.seo import (
    build_canonical_url,
    build_site_graph,
    render_json_ld,
)
from a_core.seo import site_origin as _site_origin

register = template.Library()


@register.simple_tag
def json_ld(data):
    """Render any Schema.org dict/list inside an XSS-safe JSON-LD script tag."""
    return render_json_ld(data)


@register.simple_tag(takes_context=True)
def site_json_ld(context):
    """Render the global HardwareStore + WebSite JSON-LD graph."""
    return render_json_ld(build_site_graph(context.get("request")))


@register.simple_tag(takes_context=True)
def site_origin(context):
    """Return the canonical scheme + host origin."""
    return _site_origin(context.get("request"))


@register.simple_tag(takes_context=True)
def canonical_url(context):
    """Return the canonical URL from context['seo'] or build a clean one from request.path."""
    seo = context.get("seo")
    if isinstance(seo, dict) and seo.get("canonical_url"):
        return seo["canonical_url"]
    request = context.get("request")
    if request is not None:
        return build_canonical_url(request)
    return ""
