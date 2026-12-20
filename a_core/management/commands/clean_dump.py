import sys

from django.apps import apps
from django.core.management import call_command
from django.core.management.base import BaseCommand

DEFAULT_EXCLUDES = [
    "contenttypes",
    "sessions",
    "auth.Permission",
    "admin.LogEntry",
    "token_blacklist.OutstandingToken",
    "token_blacklist.BlacklistedToken",
]


def get_active_excludes(candidates=DEFAULT_EXCLUDES) -> list[str]:
    """Keep only excludes whose app label is installed in the current project."""
    active = []
    for entry in candidates:
        app_label = entry.split(".", 1)[0]
        try:
            apps.get_app_config(app_label)
        except LookupError:
            continue
        active.append(entry)
    return active


class Command(BaseCommand):
    help = "Dump data excluding system models, with UTF-8 support for non-ASCII characters."

    def add_arguments(self, parser):
        parser.add_argument(
            "-o",
            "--output",
            dest="output",
            help="Output file path. If omitted, dumps to stdout.",
        )
        parser.add_argument(
            "--indent", type=int, default=2, help="JSON indentation level (default: 2)."
        )

    def handle(self, *args, **options):
        dump_args = ["--indent", str(options["indent"])]

        for exclude in get_active_excludes():
            dump_args.extend(["--exclude", exclude])

        if options["output"]:
            dump_args.extend(["-o", options["output"]])

        try:
            call_command("dumpdata", *dump_args)
            if options["output"]:
                self.stdout.write(
                    self.style.SUCCESS(f"Data dumped to {options['output']}")
                )
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"Error: {e}"))
            sys.exit(1)
