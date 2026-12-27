from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import User

PASSWORD = "very-long-password-1"


class UserModelTests(TestCase):
    def test_email_is_normalized_to_lowercase(self):
        user = User.objects.create_user(email="Owner@Example.KZ", password=PASSWORD)
        self.assertEqual(user.email, "owner@example.kz")
        self.assertTrue(user.check_password(PASSWORD))

    def test_email_is_unique(self):
        User.objects.create_user(email="a@example.kz", password=PASSWORD)
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(email="a@example.kz", password="very-long-password-2")

    def test_superuser_gets_admin_role(self):
        admin = User.objects.create_superuser(email="admin@example.kz", password=PASSWORD)
        self.assertEqual(admin.role, "admin")
        self.assertTrue(admin.is_staff)
