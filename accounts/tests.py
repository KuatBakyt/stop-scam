import re

from django.core import mail, signing
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from audit.models import AuditLog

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


class RegistrationTests(TestCase):
    url = reverse("register")

    def payload(self, **overrides):
        data = {
            "email": "New@Example.KZ",
            "password1": PASSWORD,
            "password2": PASSWORD,
            "accept_terms": "on",
        }
        data.update(overrides)
        return data

    def test_registration_creates_unverified_user_and_sends_email(self):
        response = self.client.post(self.url, self.payload())

        self.assertRedirects(response, reverse("verify-sent"))
        user = User.objects.get(email="new@example.kz")
        self.assertFalse(user.is_email_verified)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/accounts/verify/", mail.outbox[0].body)
        self.assertTrue(AuditLog.objects.filter(action="user.register", object_id=user.pk).exists())

    def test_verification_link_activates_account(self):
        self.client.post(self.url, self.payload())
        token = re.search(r"/accounts/verify/([^/\s]+)/", mail.outbox[0].body).group(1)

        response = self.client.get(reverse("verify-email", args=[token]))

        self.assertRedirects(response, reverse("login"))
        self.assertTrue(User.objects.get(email="new@example.kz").is_email_verified)

    def test_invalid_verification_token_is_rejected(self):
        response = self.client.get(reverse("verify-email", args=["not-a-token"]))
        self.assertContains(response, "Ссылка недействительна", status_code=400)

    def test_tampered_token_is_rejected(self):
        user = User.objects.create_user(email="t@example.kz", password=PASSWORD)
        token = signing.TimestampSigner(salt="accounts.verify-email").sign(str(user.pk))
        response = self.client.get(reverse("verify-email", args=[token + "x"]))
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.get(pk=user.pk).is_email_verified)

    def test_existing_email_gets_same_response_and_no_email(self):
        User.objects.create_user(email="new@example.kz", password=PASSWORD)
        response = self.client.post(self.url, self.payload())

        self.assertRedirects(response, reverse("verify-sent"))
        self.assertEqual(User.objects.filter(email="new@example.kz").count(), 1)
        self.assertEqual(len(mail.outbox), 0)

    def test_password_mismatch_is_rejected(self):
        response = self.client.post(self.url, self.payload(password2="another-long-password-2"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Пароли не совпадают.")
        self.assertFalse(User.objects.exists())

    def test_short_password_is_rejected(self):
        response = self.client.post(self.url, self.payload(password1="short1", password2="short1"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())

    def test_terms_are_required(self):
        response = self.client.post(self.url, self.payload(accept_terms=""))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Нужно принять правила")
        self.assertFalse(User.objects.exists())


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="user@example.kz", password=PASSWORD, is_email_verified=True)

    def test_wrong_password_does_not_log_in(self):
        response = self.client.post(reverse("login"), {"username": "user@example.kz", "password": "wrong-password-1"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_correct_password_logs_in(self):
        response = self.client.post(reverse("login"), {"username": "USER@example.kz", "password": PASSWORD})
        self.assertRedirects(response, reverse("home"))
        self.assertEqual(self.client.session["_auth_user_id"], str(self.user.pk))

    def test_logout_requires_post(self):
        self.client.login(username="user@example.kz", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)

        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("home"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_unverified_user_sees_notice(self):
        User.objects.create_user(email="new@example.kz", password=PASSWORD)
        self.client.login(username="new@example.kz", password=PASSWORD)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Подтвердите email")

    def test_header_shows_login_links_for_guests(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("login"))
        self.assertContains(response, reverse("register"))


class PasswordResetTests(TestCase):
    def test_reset_email_is_sent_for_existing_account(self):
        User.objects.create_user(email="user@example.kz", password=PASSWORD, is_email_verified=True)

        response = self.client.post(reverse("password-reset"), {"email": "user@example.kz"})

        self.assertRedirects(response, reverse("password-reset-done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/accounts/reset/", mail.outbox[0].body)

    def test_unknown_email_gets_same_response_without_email(self):
        response = self.client.post(reverse("password-reset"), {"email": "nobody@example.kz"})
        self.assertRedirects(response, reverse("password-reset-done"))
        self.assertEqual(len(mail.outbox), 0)
