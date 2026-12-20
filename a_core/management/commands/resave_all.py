# management/commands/resave_all.py
"""
python manage.py resave_all
python manage.py resave_all --app myapp
python manage.py resave_all --model logistics.Shipment
python manage.py resave_all --dry-run
 or
from django.apps import apps
for model in apps.get_models():
    if model._meta.auto_created:
        continue
    for obj in model.objects.iterator():
        obj.save()
"""
from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "Re-save all instances of all models to trigger clean()/save() logic."

    def add_arguments(self, parser):
        parser.add_argument(
            '--app', action='append', default=[],
            help='Limit to specific app label(s). Can be repeated.'
        )
        parser.add_argument(
            '--model', action='append', default=[],
            help='Limit to specific model(s) as app_label.ModelName.'
        )
        parser.add_argument(
            '--batch-size', type=int, default=500,
        )
        parser.add_argument(
            '--dry-run', action='store_true',
        )

    def handle(self, *args, **options):
        app_labels = set(options['app'])
        model_names = set(options['model'])
        batch_size = options['batch_size']
        dry_run = options['dry_run']

        for model in apps.get_models():
            app_label = model._meta.app_label
            label = f"{app_label}.{model.__name__}"

            if app_labels and app_label not in app_labels:
                continue
            if model_names and label not in model_names:
                continue

            # Skip auto-created / proxy if desired
            if model._meta.auto_created:
                continue

            count = model.objects.count()
            self.stdout.write(f"{label}: {count} rows")

            if dry_run:
                continue

            with transaction.atomic():
                for obj in model.objects.iterator(chunk_size=batch_size):
                    obj.save()