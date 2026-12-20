import os
import uuid
from pathlib import PurePosixPath

from django.db.models.fields.files import FieldFile
from django.shortcuts import get_object_or_404
from django.utils.timezone import now


def model_to_full_dict(instance):
    """Returns a dict of all fields (including FileFields) for a model instance."""
    data = {}
    for field in instance._meta.get_fields():
        if hasattr(instance, field.name):
            value = getattr(instance, field.name)
            if isinstance(value, FieldFile):
                data[field.name] = value.url if value else None
            else:
                data[field.name] = value
    return data


def get_object_or_none(model, **kwargs):
    """Returns a matching object or None if not found."""
    try:
        return model.objects.get(**kwargs)
    except model.DoesNotExist:
        return None


def get_by_natural_key_or_404(model, *args):
    """
    Returns an object by natural key or raises Http404.
    Define ``natural_key_fields = ("field_a", ...)`` as a class attribute on the model.
    """
    fields = getattr(model, "natural_key_fields", None)
    if not fields or len(fields) != len(args):
        raise ValueError(
            f"{model.__name__}.natural_key_fields must match the {len(args)} positional arguments."
        )
    return get_object_or_404(model, **dict(zip(fields, args)))


class GenerateUniqueFileName:
    """
    Callable ``upload_to`` helper generating POSIX storage paths:
    ``<base_folder>/<year>/<uuid><ext>``.
    """

    def __init__(self, base_folder):
        self.base_folder = base_folder

    def __call__(self, instance, filename):
        ext = os.path.splitext(filename)[1].lower()
        unique_name = f"{uuid.uuid4().hex}{ext}"
        year = str(now().year)
        return PurePosixPath(self.base_folder, year, unique_name).as_posix()

    def deconstruct(self):
        return (
            f"{self.__module__}.{self.__class__.__name__}",
            [self.base_folder],
            {},
        )
