import json

from .fields import HoneyPotField
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _
# ? ----------------------------------------------------------------
# ? end imports
# ? ----------------------------------------------------------------


# *=================================================================
# * Field mixins
# *=================================================================

class HoneyPotMixin:
    """
    Automatically adds a honeypot field to any form using this mixin.
    Usage:
        class MyForm(HoneyPotMixin, forms.Form):
            name = forms.CharField()
    Note: no validation needed here since clean() exists in HoneyPotField()
          ! HoneyPotMixin must be referenced first
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['honeypot'] = HoneyPotField()


class DisableAutocompleteMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['autocomplete'] = 'off'


class BootstrapFormMixin:
    """
    A very quick way to style a form with Bootstrap classes.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_type = field.widget.__class__.__name__.lower()
            existing_classes = field.widget.attrs.get('class', '')

            if widget_type == 'select':
                field.widget.attrs['class'] = f"{existing_classes} form-select border-secondary w-100".strip()
            elif widget_type in ['textinput', 'textarea']:
                field.widget.attrs['class'] = f"{existing_classes} form-control w-100".strip()


class ReadOnlyFieldsMixin:
    """
    - Description : make specific form fields readonly
    - Usage : 
            class MyForm(ReadOnlyFieldsMixin, forms.ModelForm):
                readonly_fields = ['email']
    """
    readonly_fields = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in self.readonly_fields:
            if name in self.fields:
                self.fields[name].disabled = True


class OptionalFieldsMixin:
    """
    - Description : make specific form fields optional (useful in ModelForm)
    - Usage : 
            class MyForm(OptionalFieldsMixin, forms.ModelForm):
                optional_fields = ['email']
    """
    optional_fields = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in self.optional_fields:
            if name in self.fields:
                self.fields[name].required = False


class LowerTrimInputMixin:
    def clean(self, value):
        value = super().clean(value)
        if isinstance(value, str):
            value = value.lower().strip()
        return value


class UnsavedFormWarningMixin:
    """
    Adds a reusable unsaved-form warning for one HTML form.
    Usage: place UnsavedFormWarningMixin in your form class and include
    ``{{ form.unsaved_form_warning_script }}`` inside the `<form>` in your template.
    """

    unsaved_warning_message = _("You have unsaved changes. Are you sure you want to leave?")
    unsaved_form_warning_enabled = True
    unsaved_form_warning_form_id = None

    def __init__(self, *args, **kwargs):
        self.unsaved_form_warning_form_id = kwargs.pop(
            "unsaved_form_warning_form_id",
            self.unsaved_form_warning_form_id,
        )
        super().__init__(*args, **kwargs)

    def get_unsaved_warning_message(self):
        return str(self.unsaved_warning_message)

    @staticmethod
    def _safe_js_literal(value: str) -> str:
        return (
            json.dumps(value)
            .replace("<", "\\u003c")
            .replace(">", "\\u003e")
            .replace("&", "\\u0026")
            .replace("\u2028", "\\u2028")
            .replace("\u2029", "\\u2029")
        )

    @property
    def unsaved_form_warning_script(self):
        if not self.unsaved_form_warning_enabled:
            return ""

        message_js = self._safe_js_literal(self.get_unsaved_warning_message())

        if self.unsaved_form_warning_form_id:
            form_id_js = self._safe_js_literal(str(self.unsaved_form_warning_form_id))
            form_lookup = f"document.getElementById({form_id_js})"
        else:
            form_lookup = 'document.currentScript.closest("form")'

        return mark_safe(
            f"""
            <script>
            (function() {{
                const form = {form_lookup};
                if (!form) return;

                const message = {message_js};
                const initialData = new FormData(form);
                let isDirty = false;

                const checkDirty = () => {{
                    const currentData = new FormData(form);
                    const keys = new Set();

                    for (const [key] of initialData) keys.add(key);
                    for (const [key] of currentData) keys.add(key);

                    for (const key of keys) {{
                        const initialValues = initialData.getAll(key);
                        const currentValues = currentData.getAll(key);

                        if (initialValues.length !== currentValues.length) {{
                            isDirty = true;
                            return;
                        }}

                        for (let i = 0; i < initialValues.length; i++) {{
                            if (initialValues[i] !== currentValues[i]) {{
                                isDirty = true;
                                return;
                            }}
                        }}
                    }}

                    isDirty = false;
                }};

                form.addEventListener('input', checkDirty);
                form.addEventListener('change', checkDirty);
                form.addEventListener('reset', () => {{
                    setTimeout(() => {{ isDirty = false; }}, 0);
                }});
                form.addEventListener('submit', () => {{ isDirty = false; }});

                window.addEventListener('beforeunload', (event) => {{
                    if (!isDirty) return;
                    event.preventDefault();
                    event.returnValue = message;
                    return message;
                }});
            }})();
            </script>
            """
        )
