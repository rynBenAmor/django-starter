from django.core import mail
from django.test import TestCase, override_settings

from a_core.tasks import send_email_task


@override_settings(
    MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
)
class BackgroundTasksTests(TestCase):
    def test_send_email_task_enqueues_and_delivers_multipart_email(self):
        result = send_email_task.enqueue(
            subject="Hello",
            plain_message="Plain text",
            html_message="<p>HTML body</p>",
            from_email="noreply@example.com",
            recipient_list=["alice@example.com"],
        )
        self.assertEqual(result.return_value, 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "Hello")
        self.assertEqual(mail.outbox[0].alternatives[0][0], "<p>HTML body</p>")
