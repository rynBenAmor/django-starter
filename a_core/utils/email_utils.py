
import time, logging, secrets
from typing import Set

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.contrib.sites.shortcuts import get_current_site
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.html import strip_tags
from django.utils.http import urlsafe_base64_encode

from a_core.tasks import send_email_task

# Logger
logger = logging.getLogger(__name__)

# ?-----------------------------end imports-------------------



def send_verification_email(request, user):
    token = default_token_generator.make_token(user)
    uid = urlsafe_base64_encode(force_bytes(user.pk))

    domain = get_current_site(request).domain
    scheme = request.scheme
    path = reverse("accounts:verify_email", kwargs={"uidb64": uid, "token": token})
    link = f"{scheme}://{domain}{path}"

    subject = "Activer votre compte"
    context = {
        "user": user,
        "activation_link": link,
    }
    html_message = render_to_string("registration/verify_your_email.html", context)
    plain_message = render_to_string("registration/verify_your_email.txt", context)

    if settings.DEBUG:
        logger.info("Verification link for %s: %s", user.email, link)

    try:
        send_email_task.enqueue(
            subject=subject,
            plain_message=plain_message,
            html_message=html_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
        )
    except Exception:
        logger.exception("Failed to enqueue/send verification email to %s", user.email)


def send_2fa_code(request, user, subject="Your 2FA Code", email_template=None):
    """
    Generates a 6-digit 2FA code, stores session info, and enqueues delivery via Django 6 tasks.
    """
    code = f"{secrets.randbelow(1_000_000):06d}"
    request.session["2fa_user_id"] = user.id
    request.session["2fa_code"] = code
    request.session["2fa_created_at"] = int(time.time())
    request.session["2fa_attempts"] = 0

    if email_template:
        html_message = render_to_string(email_template, {"code": code})
    else:
        html_message = f"<p>Your authentication code is <strong>{code}</strong></p>"

    plain_message = strip_tags(html_message)

    if settings.DEBUG:
        logger.info("2FA code for %s: %s", user.email, code)

    send_email_task.enqueue(
        subject=subject,
        plain_message=plain_message,
        html_message=html_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )


class EmailMATemplate:
    """
    - this is an efficient utility shortcut for creating EmailMultiAlternatives in case of
        a for loop mailing on a single SMTP connection (instead of send_mail)
    - Usage:

        from django.core.mail import get_connection

        connection = get_connection()  # Reuse the same SMTP connection
        connection.open()  # Explicitly open once for efficiency

        for user in users:

            EmailMATemplate(
                subject="Nouvel arrivage pour vous",
                template_path="emails/new_arrival_email.html", # relative to 'template/' path of course
                context={"user_name": user.get_full_name()},
                to=user.email
                connection=connection
            ).send()

        connection.close()

    """

    def __init__(
        self,
        subject: str,
        template_path: str,
        context: object = None,
        from_email: str = None,
        to: list = None,
        using: str = None,
    ):
        if not to:
            raise ValueError("Recipient 'to' must be provided.")

        self.subject = subject
        self.template_path = template_path
        self.context = context or {}
        self.from_email = from_email or settings.DEFAULT_FROM_EMAIL
        self.to = to if isinstance(to, list) else [to]
        self.using = using

    def send(self):
        html_body = render_to_string(self.template_path, self.context)
        text_body = strip_tags(html_body)

        email = EmailMultiAlternatives(
            subject=self.subject,
            body=text_body,
            from_email=self.from_email,
            to=self.to,
        )
        email.attach_alternative(html_body, "text/html")
        email.send(using=self.using)
        return email


def email_send_safe(
    subject: str,
    html_message: str,
    to: list,
    from_email: str = None,
    fail_silently: bool = True,
    using: str = None,
):
    """Wrapper around EmailMultiAlternatives that logs failures and optionally re-raises.

    Returns the EmailMultiAlternatives instance on success, or None on failure when
    fail_silently is True.
    """
    from_email = from_email or settings.DEFAULT_FROM_EMAIL
    text_body = strip_tags(html_message)

    try:
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=from_email,
            to=to,
        )
        email.attach_alternative(html_message, "text/html")
        email.send(using=using)
        return email
    except Exception:
        logger.exception("Failed to send email to %s", to)
        if not fail_silently:
            raise
        return None



def email_is_allowed(email: str, allowed_domains: Set[str]) -> bool:
    """
    Checks if an email's domain is in the allowed set.

    Args:
        email (str): The email address to check.
        allowed_domains (Set[str]): Set of allowed domains (e.g., {"gmail.com", "company.com"}).

    Returns:
        bool: True if the domain is allowed, False otherwise.
    """
    # Extract domain part after '@'
    parts = email.split("@")
    if len(parts) != 2:  # Invalid email format
        return False

    domain = parts[1].lower()  # Case-insensitive comparison
    return domain in allowed_domains