from django.test import TestCase

from accounts.models import User


class UserModelTests(TestCase):
    def test_creates_multiple_users_without_username_collision(self):
        u1 = User.objects.create_user(email="Alice@Example.com", password="StrongPass!123")
        u2 = User.objects.create_user(email="bob@example.com", password="StrongPass!123")
        su = User.objects.create_superuser(email="admin@example.com", password="StrongPass!123")

        self.assertEqual(User.objects.count(), 3)
        self.assertEqual(u1.email, "alice@example.com")
        self.assertEqual(u2.email, "bob@example.com")
        self.assertTrue(su.is_staff and su.is_superuser and su.is_email_verified)
