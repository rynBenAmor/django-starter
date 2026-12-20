import secrets
import time

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.http import JsonResponse
from django.shortcuts import redirect, render, resolve_url
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme, urlsafe_base64_decode
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from a_core.decorators import ajax_required, not_authenticated_required
from a_core.utils.email_utils import send_2fa_code, send_verification_email

from .forms import LoginForm, ProfileUpdateForm, SignupForm
from .models import User

TWO_FA_SESSION_KEYS = (
    "2fa_code",
    "2fa_created_at",
    "2fa_user_id",
    "2fa_attempts",
    "2fa_next_url",
)
TWO_FA_MAX_AGE = 15 * 60  # 15 minutes
TWO_FA_MAX_ATTEMPTS = 5
TWO_FA_RESEND_COOLDOWN = 60  # seconds


def _safe_next_url(request, raw_url, fallback_name="accounts:profile"):
    if raw_url and url_has_allowed_host_and_scheme(
        url=raw_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return raw_url
    return reverse(fallback_name)


def _clear_2fa_session(session):
    for key in TWO_FA_SESSION_KEYS:
        session.pop(key, None)


def verify_email(request, uidb64, token):
    UserModel = get_user_model()
    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = UserModel.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, UserModel.DoesNotExist):
        user = None

    if user and default_token_generator.check_token(user, token):
        if user.is_email_verified:
            messages.info(
                request,
                _(
                    "your account is already email verified ! it seems you have clicked an old verification link, you can connect directly"
                ),
            )
            return redirect("accounts:login")

        user.is_email_verified = True
        user.save(update_fields=["is_email_verified"])
        messages.success(request, _("Success! you account is now up and ready to go"))
        return redirect("accounts:login")

    return render(request, "http_templates/410_invalid_token.html", status=410)


@not_authenticated_required("accounts:profile")
@ratelimit(key="ip", rate="5/h", method="POST", block=True)
def signup_view(request):
    form = SignupForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            user = User.objects.create_user(
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password1"],
                first_name=form.cleaned_data.get("first_name", ""),
                last_name=form.cleaned_data.get("last_name", ""),
                is_email_verified=False,
            )
            send_verification_email(request, user)
            messages.success(
                request,
                _("Account created! Please check your email to verify your address before logging in."),
            )
            return redirect("accounts:login")
        messages.error(request, _("Please correct the errors below."))

    return render(request, "registration/signup.html", {"form": form})


@ratelimit(key="ip", rate="10/m", method="POST", block=True)
def login_view(request):
    form = LoginForm(request.POST or None)

    raw_next = request.POST.get("next") or request.GET.get("next")
    next_url = _safe_next_url(request, raw_next)

    if request.method == "POST":
        if form.is_valid():
            email = form.cleaned_data.get("email").lower().strip()
            password = form.cleaned_data.get("password")

            user = authenticate(request, username=email, password=password)
            if user is not None:
                if user.check_if_email_verified:
                    if not user.enabled_2fa:
                        login(request, user)
                        return redirect(resolve_url(next_url))

                    request.session["2fa_next_url"] = next_url
                    send_2fa_code(
                        request,
                        user,
                        email_template="emails/2fa_verification_email.html",
                    )
                    messages.info(
                        request,
                        _("2FA required! a 6-digit code was sent to your email inbox"),
                    )
                    return redirect("accounts:verify_2fa")

                send_verification_email(request, user)
                messages.warning(
                    request,
                    _(
                        "make sure to check you email for a verification link, check your spam as well "
                    ),
                )
                return redirect("accounts:login")

            form.add_error(None, _("invalid credentials "))
        else:
            messages.error(request, _("please correct the errors of the form"))

    context = {
        "form": form,
        "next": next_url,
    }
    return render(request, "registration/login.html", context)


@login_required
@require_POST
def logout_view(request):
    logout(request)
    return redirect("accounts:login")


@not_authenticated_required("accounts:profile")
@ratelimit(key="ip", rate="5/m", method="POST", block=True)
def verify_2fa(request):
    session_code = request.session.get("2fa_code")
    created_at_raw = request.session.get("2fa_created_at")
    user_id = request.session.get("2fa_user_id")

    if not session_code or not created_at_raw or not user_id:
        return render(request, "http_templates/403_prohibited.html", status=403)

    try:
        created_at = int(created_at_raw)
    except (TypeError, ValueError):
        return render(request, "http_templates/403_prohibited.html", status=403)

    if request.method == "POST":
        if int(time.time()) - created_at > TWO_FA_MAX_AGE:
            _clear_2fa_session(request.session)
            messages.error(
                request, _("Your code has expired, please re-authenticate.")
            )
            return redirect("accounts:login")

        code = request.POST.get("code", "").strip()
        if secrets.compare_digest(code, str(session_code)):
            next_url = _safe_next_url(request, request.session.get("2fa_next_url"))
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                _clear_2fa_session(request.session)
                messages.error(request, _("User not found."))
                return redirect("accounts:login")

            _clear_2fa_session(request.session)
            login(request, user)
            request.session["2fa_verified"] = True
            return redirect(resolve_url(next_url))

        attempts = int(request.session.get("2fa_attempts", 0)) + 1
        if attempts >= TWO_FA_MAX_ATTEMPTS:
            _clear_2fa_session(request.session)
            messages.error(
                request,
                _("Too many invalid attempts. Please log in again."),
            )
            return redirect("accounts:login")

        request.session["2fa_attempts"] = attempts
        messages.error(request, _("Invalid code."))

    return render(request, "registration/verify_2fa.html")


@not_authenticated_required("accounts:profile")
@require_POST
@ratelimit(key="ip", rate="5/15m", method="POST", block=True)
def resend_2fa_code(request):
    user_id = request.session.get("2fa_user_id")
    created_at_raw = request.session.get("2fa_created_at")
    if not user_id:
        return render(request, "http_templates/403_prohibited.html", status=403)

    try:
        created_at = int(created_at_raw or 0)
    except (TypeError, ValueError):
        created_at = 0

    elapsed = int(time.time()) - created_at
    if elapsed < TWO_FA_RESEND_COOLDOWN:
        remaining = TWO_FA_RESEND_COOLDOWN - elapsed
        messages.warning(
            request,
            _("Please wait %(seconds)d seconds before requesting a new code.") % {"seconds": remaining},
        )
        return redirect("accounts:verify_2fa")

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        _clear_2fa_session(request.session)
        return redirect("accounts:login")

    send_2fa_code(request, user, email_template="emails/2fa_verification_email.html")
    messages.info(request, _("A new 6-digit verification code has been sent to your email."))
    return redirect("accounts:verify_2fa")


@login_required
@require_POST
@ajax_required(header_value="MadeWithFetch")
def toggle_2fa_status_ajax(request):
    user = request.user
    user.enabled_2fa = not user.enabled_2fa
    user.save(update_fields=["enabled_2fa"])
    if user.enabled_2fa:
        request.session["2fa_verified"] = True
    else:
        request.session.pop("2fa_verified", None)
    return JsonResponse({"success": True, "enabled_2fa": user.enabled_2fa})


@login_required
def profile_view(request):
    form = ProfileUpdateForm(request.POST or None, instance=request.user)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, _("Your profile has been updated."))
            return redirect("accounts:profile")
        messages.error(request, _("Please correct the errors below."))
    return render(request, "accounts/profile.html", {"user": request.user, "form": form})


def custom_404(request, *args, **kwargs):
    return render(request, "http_templates/404.html", status=404)


def custom_403(request, exception=None):
    return render(request, "http_templates/403_prohibited.html", status=403)


def custom_429(request, exception=None):
    return render(request, "http_templates/429_too_many_requests.html", status=429)


def csrf_failure(request, reason=""):
    return render(request, "http_templates/403_prohibited.html", status=403)


def custom_400(request, *args, **kwargs):
    return render(request, "http_templates/400_bad_request.html", status=400)


def custom_500(request, *args, **kwargs):
    return render(request, "http_templates/500_internal_server_error.html", status=500)
