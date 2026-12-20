from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.test import TestCase

from accounts.models import User


class UserAdminTests(TestCase):
    def test_user_admin_subclasses_django_user_admin_and_hashes_password(self):
        password = "StrongPass!123"
        ma = admin.site._registry[User]
        self.assertIsInstance(ma, BaseUserAdmin)

        form = ma.add_form(
            data={
                "email": "newadmin@example.com",
                "usable_password": "true",
                "password1": password,
                "password2": password,
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        created = form.save()
        self.assertNotEqual(created.password, password)
        self.assertTrue(created.check_password(password))
