import sys
from django.core.management.base import BaseCommand
from django.core.management import call_command


class Command(BaseCommand):
    help = "Dump data excluding system models, with UTF-8 support for French characters."
    # python -Xutf8 manage.py dump_clean -o fixtures/data.json
    def add_arguments(self, parser):
        parser.add_argument(
            "-o", "--output",
            dest="output",
            help="Output file path. If omitted, dumps to stdout.",
        )
        parser.add_argument(
            "--indent", type=int, default=2, help="JSON indentation level (default: 2)."
        )

    def handle(self, *args, **options):
        excludes = [
            "contenttypes",
            "sessions.session",
            "sessions",
            "auth.Permission",
            "admin.LogEntry",
            "token_blacklist.OutstandingToken",
            "token_blacklist.BlacklistedToken",
        ]

        # Build the dumpdata command arguments
        dump_args = ["--indent", str(options["indent"])]

        for exclude in excludes:
            dump_args.extend(["--exclude", exclude])

        if options["output"]:
            dump_args.extend(["-o", options["output"]])

        # Force UTF-8 output on Windows
        # The -Xutf8 flag must be passed to the Python interpreter, not here.
        # So we rely on the shell invocation.
        try:
            call_command("dumpdata", *dump_args)
            if options["output"]:
                self.stdout.write(
                    self.style.SUCCESS(f"Data dumped to {options['output']}")
                )
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"Error: {e}"))
            sys.exit(1)