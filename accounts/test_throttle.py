from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from .models import User

PASSWORD = "very-long-password-1"


class LoginThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(email="throttle@example.kz", password=PASSWORD, is_email_verified=True)

    def test_locks_after_repeated_failures_even_with_correct_password(self):
        for _ in range(5):
            self.client.post(reverse("login"), {"username": "throttle@example.kz", "password": "wrong-password-1"})

        response = self.client.post(reverse("login"), {"username": "throttle@example.kz", "password": PASSWORD})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Слишком много неудачных попыток")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_successful_login_resets_counter(self):
        for _ in range(3):
            self.client.post(reverse("login"), {"username": "throttle@example.kz", "password": "wrong-password-1"})
        response = self.client.post(reverse("login"), {"username": "throttle@example.kz", "password": PASSWORD})
        self.assertRedirects(response, reverse("home"))
        self.client.logout()

        for _ in range(4):
            self.client.post(reverse("login"), {"username": "throttle@example.kz", "password": "wrong-password-1"})
        response = self.client.post(reverse("login"), {"username": "throttle@example.kz", "password": PASSWORD})
        self.assertRedirects(response, reverse("home"))


class LegalPagesTests(TestCase):
    def test_legal_pages_render_as_drafts(self):
        for name in ["rules", "privacy", "terms"]:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Черновик")
