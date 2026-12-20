import os
import subprocess
import sys
import tarfile
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Back up the PostgreSQL database, media/, and fixtures."

    """
    # Normal use — writes to ./backups/
    python manage.py backup_psql

    # Custom backup root
    python manage.py backup_psql --backup-dir /var/backups/myproject

    # Skip one or more steps
    python manage.py backup_psql --skip-media
    python manage.py backup_psql --skip-fixtures
    python manage.py backup_psql --skip-db
    """

    def add_arguments(self, parser):
        parser.add_argument(
            "--backup-dir",
            default="backups",
            help="Root directory for backups (default: ./backups).",
        )
        parser.add_argument("--skip-db", action="store_true")
        parser.add_argument("--skip-media", action="store_true")
        parser.add_argument("--skip-fixtures", action="store_true")

    def handle(self, *args, **options):
        backup_root = Path(options["backup_dir"])
        backup_root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        db = settings.DATABASES["default"]

        if not options["skip_db"]:
            db_path = self._run_db_backup(db, backup_root, stamp)
            self.stdout.write(self.style.SUCCESS(f"DB backup:       {db_path}"))

        if not options["skip_media"]:
            media_path = self._run_media_backup(backup_root, stamp)
            self.stdout.write(self.style.SUCCESS(f"Media backup:    {media_path}"))

        if not options["skip_fixtures"]:
            fixtures_path = self._run_fixtures_backup(backup_root, stamp)
            self.stdout.write(self.style.SUCCESS(f"Fixtures backup: {fixtures_path}"))

        self.stdout.write(self.style.SUCCESS(f"\nAll backups under: {backup_root}"))

    # ────────────────────────────────────────────────────────────
    def _run_db_backup(self, db, backup_root, stamp):
        if "postgresql" not in db.get("ENGINE", ""):
            raise CommandError(
                f"backup_psql requires a PostgreSQL database (current engine: {db.get('ENGINE')})."
            )

        psql_dir = backup_root / "psql"
        psql_dir.mkdir(parents=True, exist_ok=True)
        path = psql_dir / f"backup_{db['NAME']}_{stamp}.dump"

        cmd = [
            "pg_dump",
            "-h", db.get("HOST") or "localhost",
            "-p", str(db.get("PORT") or 5432),
            "-U", db["USER"],
            "-Fc",
            "-f", str(path),
            db["NAME"],
        ]

        env = os.environ.copy()
        if db.get("PASSWORD"):
            env["PGPASSWORD"] = db["PASSWORD"]

        try:
            subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
        except FileNotFoundError:
            raise CommandError(
                "pg_dump not found. Install PostgreSQL client tools or add them to PATH."
            )
        except subprocess.CalledProcessError as e:
            raise CommandError(f"pg_dump failed:\n{e.stderr}")

        self._assert_nonempty(path, "DB dump")
        return path

    # ────────────────────────────────────────────────────────────
    def _run_media_backup(self, backup_root, stamp):
        media_dir = Path(settings.MEDIA_ROOT)
        if not media_dir.exists():
            self.stdout.write(self.style.WARNING(
                f"MEDIA_ROOT does not exist ({media_dir}), skipping media backup."
            ))
            return None

        media_backup_dir = backup_root / "media"
        media_backup_dir.mkdir(parents=True, exist_ok=True)
        path = media_backup_dir / f"media-{stamp}.tar.gz"

        try:
            with tarfile.open(path, "w:gz") as tar:
                tar.add(media_dir, arcname=media_dir.name)
        except (OSError, tarfile.TarError) as e:
            raise CommandError(f"Media backup failed:\n{e}")

        self._assert_nonempty(path, "Media archive")
        return path

    # ────────────────────────────────────────────────────────────
    def _run_fixtures_backup(self, backup_root, stamp):
        fixtures_dir = backup_root / "fixtures"
        fixtures_dir.mkdir(parents=True, exist_ok=True)
        path = fixtures_dir / f"data_{stamp}.json"

        cmd = [
            sys.executable,
            "-Xutf8",
            str(Path(settings.BASE_DIR) / "manage.py"),
            "clean_dump",
            "-o",
            str(path),
        ]

        try:
            subprocess.run(cmd, capture_output=True, text=True, check=True)
        except subprocess.CalledProcessError as e:
            raise CommandError(f"clean_dump failed:\n{e.stderr}")

        self._assert_nonempty(path, "Fixtures file")
        return path

    # ────────────────────────────────────────────────────────────
    @staticmethod
    def _assert_nonempty(path, label):
        if not path.exists() or path.stat().st_size == 0:
            raise CommandError(f"{label} is empty or missing: {path}")