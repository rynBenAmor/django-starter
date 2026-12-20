# accounts/urls.py
from django.contrib.auth.views import (
    PasswordChangeDoneView,
    PasswordChangeView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.urls import path, reverse_lazy
from django.utils.decorators import method_decorator
from django_ratelimit.decorators import ratelimit

from . import views

app_name = "accounts"

RateLimitedPasswordResetView = method_decorator(
    ratelimit(key="ip", rate="5/h", method="POST", block=True),
    name="post",
)(PasswordResetView)

urlpatterns = [
    path("signup/", views.signup_view, name="signup"),
    path("verify_email/<str:uidb64>/<str:token>/", views.verify_email, name="verify_email"),
    path("verify_2fa/", views.verify_2fa, name="verify_2fa"),
    path("resend_2fa/", views.resend_2fa_code, name="resend_2fa"),
    path("ajax/toggle-2fa-status/", views.toggle_2fa_status_ajax, name="toggle_2fa_ajax"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.profile_view, name="profile"),
    path(
        "password_change/",
        PasswordChangeView.as_view(
            template_name="registration/password_change_form.html",
            success_url=reverse_lazy("accounts:password_change_done"),
        ),
        name="password_change",
    ),
    path(
        "password_change/done/",
        PasswordChangeDoneView.as_view(
            template_name="registration/password_change_done.html",
        ),
        name="password_change_done",
    ),
    path(
        "reset_password/",
        RateLimitedPasswordResetView.as_view(
            email_template_name="registration/password_reset_email.txt",
            html_email_template_name="registration/password_reset_email.html",
            subject_template_name="registration/password_reset_subject.txt",
            success_url=reverse_lazy("accounts:password_reset_done"),
        ),
        name="reset_password",
    ),
    path(
        "password_reset_confirm/<uidb64>/<token>/",
        PasswordResetConfirmView.as_view(
            success_url=reverse_lazy("accounts:password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "password_reset_done/",
        PasswordResetDoneView.as_view(),
        name="password_reset_done",
    ),
    path(
        "password_reset_complete/",
        PasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
]
