from django import forms
from django.utils.translation import gettext_lazy as _

from a_core.mixins import HoneyPotMixin, UnsavedFormWarningMixin

# ? ----------------------------------------------------------------
# ? end imports
# ? ----------------------------------------------------------------



class LoginForm(HoneyPotMixin, UnsavedFormWarningMixin, forms.Form):

    email = forms.EmailField(max_length=255, required=True,
                             label=_("email"),
                             widget= forms.EmailInput(
                                 attrs={"placeholder": _("email")}
                             ))
    
    password = forms.CharField(
        label=_("password"),
        widget= forms.PasswordInput(
            attrs={
                "placeholder": _("password")
            }
        )
    )

    def clean_email(self):
        email = self.cleaned_data.get('email', '')
        return email.lower().strip()

