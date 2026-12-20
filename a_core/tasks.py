import logging

from django.core.mail import EmailMultiAlternatives
from django.tasks import task

logger = logging.getLogger(__name__)


@task
def send_email_task(
    subject: str,
    plain_message: str,
    html_message: str,
    from_email: str,
    recipient_list: list[str],
    using: str | None = None,
) -> int:
    """
    Django 6 background task for sending transactional emails.

    Arguments are plain JSON-serializable primitives so this task works identically
    with ImmediateBackend (dev/tests) and external queue backends (production).
    """
    email = EmailMultiAlternatives(
        subject=subject,
        body=plain_message,
        from_email=from_email,
        to=recipient_list,
    )
    if html_message:
        email.attach_alternative(html_message, "text/html")
    return email.send(using=using)
