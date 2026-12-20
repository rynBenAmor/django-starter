from django import forms
from django.test import TestCase

from a_core.mixins import UnsavedFormWarningMixin
from accounts.forms import LoginForm


class UnsavedFormWarningMixinTests(TestCase):
    def test_class_attribute_form_id_is_preserved_and_escaped(self):
        class DemoForm(UnsavedFormWarningMixin, forms.Form):
            unsaved_form_warning_form_id = "profile-form"
            unsaved_warning_message = "Wait! Don't lose </script><script>alert(1)</script>"
            name = forms.CharField()

        form = DemoForm()
        self.assertEqual(form.unsaved_form_warning_form_id, "profile-form")
        script = form.unsaved_form_warning_script
        self.assertIn('document.getElementById("profile-form")', script)
        self.assertNotIn("</script><script>", script)
        self.assertIn("\\u003c/script\\u003e", script)
        self.assertNotIn("<script>", str(form))

    def test_login_form_does_not_include_unsaved_warning_mixin(self):
        self.assertFalse(issubclass(LoginForm, UnsavedFormWarningMixin))
