#pip install weasyprint
#download https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases 
# or sudo apt install libpangocairo-1.0-0 libcairo2 libgdk-pixbuf2.0-0 libffi-dev
import re

from django.core.files.base import ContentFile
from django.http import HttpResponse
from django.template.loader import get_template


def _sanitize_filename(filename: str) -> str:
    cleaned = re.sub(r'[^A-Za-z0-9._-]+', "_", str(filename or "document.pdf")).strip("._")
    return cleaned or "document.pdf"


def render_pdf_from_template(request, template_name, context, filename="document.pdf", return_file=False):
    """
    Renders a PDF from an HTML template using WeasyPrint (optional extra: requirements.extra.txt).
    """
    try:
        import weasyprint
    except ImportError as exc:
        raise ImportError(
            "WeasyPrint is required for PDF rendering. Install it via: pip install -r requirements.extra.txt"
        ) from exc
    safe_filename = _sanitize_filename(filename)
    render_context = dict(context)
    render_context["domain"] = request.build_absolute_uri("/")[:-1]
    template = get_template(template_name)
    html = template.render(render_context)

    pdf_bytes = weasyprint.HTML(
        string=html,
        base_url=request.build_absolute_uri("/"),
    ).write_pdf()

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'filename="{safe_filename}"'
    response.write(pdf_bytes)

    if return_file:
        return response, ContentFile(pdf_bytes, name=safe_filename)
    return response
