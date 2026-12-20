import os
import subprocess
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = "Back up the database, then drop all tables. DANGEROUS."
    """
    # Normal use — prompts for confirmation, backs up, drops
    python manage.py drop_all_tables

    # Automated (CI, scripts) — skips prompt
    python manage.py drop_all_tables --yes

    # Custom backup location
    python manage.py drop_all_tables --backup-dir /var/backups/myproject

    # Emergency (no backup — dangerous)
    python manage.py drop_all_tables --yes --skip-backup
    """

    def add_arguments(self, parser):
        parser.add_argument(
            "--backup-dir",
            default="backups",
            help="Directory to store the backup file (default: ./backups).",
        )
        parser.add_argument(
            "--skip-backup",
            action="store_true",
            help="Skip the pg_dump backup step. Do not use unless you know what you're doing.",
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Skip the confirmation prompt.",
        )
        parser.add_argument(
            "--force-production",
            action="store_true",
            help="Explicitly allow dropping tables when DEBUG=False.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force_production"]:
            raise CommandError(
                "Refusing to drop all tables when DEBUG=False. Pass --force-production to override."
            )

        db = settings.DATABASES["default"]
        if "postgresql" not in db.get("ENGINE", ""):
            raise CommandError(
                f"drop_all_tables requires a PostgreSQL database (current engine: {db.get('ENGINE')})."
            )

        # ─── Confirmation prompt ─────────────────────────────────
        if not options["yes"]:
            self.stdout.write(
                self.style.WARNING(
                    f"\nAbout to BACK UP and DROP ALL TABLES in database "
                    f"'{db['NAME']}' on '{db['HOST'] or 'localhost'}'.\n"
                    f"This cannot be undone (except by restoring the backup).\n"
                )
            )
            confirm = input("Type 'DROP' to confirm: ")
            if confirm != "DROP":
                self.stdout.write(self.style.ERROR("Aborted."))
                return

        # ─── Backup step ─────────────────────────────────────────
        backup_path = None
        if not options["skip_backup"]:
            backup_path = self._run_backup(db, options["backup_dir"])
            self.stdout.write(
                self.style.SUCCESS(f"Backup written to: {backup_path}")
            )

        # ─── Drop step ───────────────────────────────────────────
        self._drop_all_tables()
        self.stdout.write(self.style.SUCCESS("All tables dropped."))

        if backup_path:
            self.stdout.write(
                self.style.WARNING(
                    f"\nTo restore: pg_restore -U {db['USER']} -d {db['NAME']} "
                    f"--clean {backup_path}"
                )
            )

    # ────────────────────────────────────────────────────────────
    def _run_backup(self, db, backup_dir):
        """Run pg_dump and return the backup file path."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"backup_{db['NAME']}_{timestamp}.dump"
        backup_path = Path(backup_dir) / "psql" / filename
        backup_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            "pg_dump",
            "-h", db.get("HOST") or "localhost",
            "-p", str(db.get("PORT") or 5432),
            "-U", db["USER"],
            "-Fc",                    # compressed custom format
            "-f", str(backup_path),
            db["NAME"],
        ]

        # Pass password via env var to avoid interactive prompt
        env = os.environ.copy()
        if db.get("PASSWORD"):
            env["PGPASSWORD"] = db["PASSWORD"]

        try:
            result = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
        except FileNotFoundError:
            raise CommandError(
                "pg_dump not found. Install PostgreSQL client tools or add them to PATH."
            )
        except subprocess.CalledProcessError as e:
            raise CommandError(f"pg_dump failed:\n{e.stderr}")

        if not backup_path.exists() or backup_path.stat().st_size == 0:
            raise CommandError(f"Backup file is empty: {backup_path}")

        return backup_path

    # ────────────────────────────────────────────────────────────
    def _drop_all_tables(self):
        with connection.cursor() as cursor:
            cursor.execute("""
                DO $$ DECLARE
                  r RECORD;
                BEGIN
                  FOR r IN (
                    SELECT tablename FROM pg_tables WHERE schemaname = 'public'
                  ) LOOP
                    EXECUTE 'DROP TABLE IF EXISTS '
                      || quote_ident(r.tablename) || ' CASCADE';
                  END LOOP;
                END $$;
            """)
