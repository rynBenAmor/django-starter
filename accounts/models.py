from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _
from .managers import CustomUserManager
# Create your models here.


class User(AbstractUser):
    username = None
    email = models.EmailField(_("email address"), unique=True, blank=False)

    is_email_verified = models.BooleanField(_("email verified"), default=False)
    enabled_2fa = models.BooleanField(_("2FA enabled"), default=False)

    REQUIRED_FIELDS = []
    USERNAME_FIELD = "email"

    objects = CustomUserManager()

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        self.email = self.email.lower().strip()
        super().save(*args, **kwargs)

    @property
    def check_if_email_verified(self):
        return self.is_email_verified or self.is_staff


        

