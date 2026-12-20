# * python manage.py migratestart
from django.core.management.base import BaseCommand
from django.core.management import call_command



class Command(BaseCommand):
    help = "Run makemigrations, migrate, and runserver in sequence."

    def handle(self, *args, **options):
        call_command("makemigrations")
        call_command("migrate")
        call_command("runserver")