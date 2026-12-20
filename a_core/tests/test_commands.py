from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from a_core.management.commands.clean_dump import get_active_excludes


class ManagementCommandsTests(TestCase):
    def test_clean_dump_filters_out_uninstalled_apps(self):
        excludes = get_active_excludes()
        self.assertIn("contenttypes", excludes)
        self.assertIn("sessions", excludes)
        self.assertNotIn("token_blacklist.OutstandingToken", excludes)
        self.assertNotIn("token_blacklist.BlacklistedToken", excludes)

    @override_settings(DEBUG=False)
    def test_drop_all_tables_refuses_when_debug_is_false(self):
        with self.assertRaises(CommandError):
            call_command("drop_all_tables", "--yes", "--skip-backup")

    @override_settings(DEBUG=True)
    def test_drop_all_tables_and_backup_psql_reject_sqlite(self):
        with self.assertRaises(CommandError):
            call_command("drop_all_tables", "--yes", "--skip-backup")
        with self.assertRaises(CommandError):
            call_command("backup_psql", "--skip-media", "--skip-fixtures")
