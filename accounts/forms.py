from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from a_core.mixins import HoneyPotMixin

from .models import User


class LoginForm(HoneyPotMixin, forms.Form):
    email = forms.EmailField(
        max_length=255,
        required=True,
        label=_("email"),
        widget=forms.EmailInput(attrs={"placeholder": _("email"), "autocomplete": "email"}),
    )
    password = forms.CharField(
        label=_("password"),
        widget=forms.PasswordInput(
            attrs={"placeholder": _("password"), "autocomplete": "current-password"}
        ),
    )

    def clean_email(self):
        return self.cleaned_data.get("email", "").lower().strip()


class SignupForm(HoneyPotMixin, forms.Form):
    email = forms.EmailField(
        max_length=255,
        required=True,
        label=_("Email"),
        widget=forms.EmailInput(attrs={"placeholder": _("Email"), "autocomplete": "email"}),
    )
    first_name = forms.CharField(
        max_length=150,
        required=False,
        label=_("First name"),
        widget=forms.TextInput(attrs={"placeholder": _("First name"), "autocomplete": "given-name"}),
    )
    last_name = forms.CharField(
        max_length=150,
        required=False,
        label=_("Last name"),
        widget=forms.TextInput(attrs={"placeholder": _("Last name"), "autocomplete": "family-name"}),
    )
    password1 = forms.CharField(
        label=_("Password"),
        widget=forms.PasswordInput(
            attrs={"placeholder": _("Password"), "autocomplete": "new-password"}
        ),
    )
    password2 = forms.CharField(
        label=_("Confirm password"),
        widget=forms.PasswordInput(
            attrs={"placeholder": _("Confirm password"), "autocomplete": "new-password"}
        ),
    )

    def clean_email(self):
        email = self.cleaned_data.get("email", "").lower().strip()
        if User.objects.filter(email=email).exists():
            raise ValidationError(_("An account with this email already exists."))
        return email

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", _("The two password fields didn't match."))
        elif password1:
            try:
                validate_password(password1)
            except ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name")
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control", "autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"class": "form-control", "autocomplete": "family-name"}),
        }
