from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from audit.models import AuditLog
from catalog.models import Category
from search.models import Identifier

from .models import Report, ReportStatus
from .sensitive import find_sensitive_data
from .services import DAILY_LIMIT

PASSWORD = "very-long-password-1"


class SensitiveDataTests(TestCase):
    def test_detects_iin(self):
        self.assertEqual(find_sensitive_data("ИИН 900101300123, звонили"), ["iin"])

    def test_detects_card_number_with_spaces(self):
        self.assertEqual(find_sensitive_data("Карта 4111 1111 1111 1111"), ["card"])

    def test_ignores_ordinary_numbers(self):
        self.assertEqual(find_sensitive_data("Заказ 12345, сумма 45000 тенге"), [])

    def test_ignores_card_like_number_that_fails_luhn(self):
        self.assertEqual(find_sensitive_data("Номер 4111 1111 1111 1112"), [])


class ReportSubmissionTests(TestCase):
    url = reverse("report-new")

    def setUp(self):
        self.user = User.objects.create_user(email="sender@example.kz", password=PASSWORD, is_email_verified=True)
        self.category = Category.objects.get(code="fake_shop")

    def payload(self, **overrides):
        data = {
            "identifier": "https://WWW.Example.kz/offer",
            "category": self.category.pk,
            "description": "Предоплата за товар, после оплаты магазин перестал отвечать.",
            "event_date": "",
            "loss_amount": "",
            "confirm_rights": "on",
            "accept_rules": "on",
        }
        data.update(overrides)
        return data

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_unverified_user_cannot_submit(self):
        unverified = User.objects.create_user(email="new@example.kz", password=PASSWORD)
        self.client.force_login(unverified)
        response = self.client.post(self.url, self.payload())
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Report.objects.exists())

    def test_valid_domain_report_is_pending_and_hidden(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.payload(loss_amount="45000"))

        self.assertRedirects(response, reverse("my-reports"))
        report = Report.objects.get()
        self.assertEqual(report.status, ReportStatus.PENDING)
        self.assertEqual(report.reporter, self.user)
        self.assertEqual(report.identifier.normalized_value, "example.kz")
        self.assertEqual(str(report.loss_amount_kzt), "45000.00")
        self.assertTrue(AuditLog.objects.filter(action="report.create", object_id=report.pk).exists())

        search = self.client.get(reverse("search-page"), {"q": "example.kz"})
        self.assertContains(search, "Опубликованных сообщений не найдено.")

    def test_phone_is_not_accepted(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.payload(identifier="+7 700 123 45 67"))
        self.assertContains(response, "пока не принимаются")
        self.assertFalse(Report.objects.exists())
        self.assertFalse(Identifier.objects.exists())

    def test_sensitive_data_in_description_blocks_submission(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.payload(description="Мой ИИН 900101300123, переведите деньги."))
        self.assertContains(response, "Такие данные нельзя указывать.")
        self.assertFalse(Report.objects.exists())

    def test_future_event_date_is_rejected(self):
        self.client.force_login(self.user)
        future = (timezone.localdate() + timedelta(days=2)).isoformat()
        response = self.client.post(self.url, self.payload(event_date=future))
        self.assertContains(response, "не может быть в будущем")
        self.assertFalse(Report.objects.exists())

    def test_negative_loss_is_rejected(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.payload(loss_amount="-10"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Report.objects.exists())

    def test_rules_must_be_accepted(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.payload(accept_rules=""))
        self.assertContains(response, "Нужно принять правила")
        self.assertFalse(Report.objects.exists())

    def test_daily_limit_is_enforced(self):
        for _ in range(DAILY_LIMIT):
            Report.objects.create(
                identifier=Identifier.objects.create(type="domain", normalized_value=f"site{_}.kz"),
                category=self.category,
                reporter=self.user,
                description="Предыдущее сообщение для проверки лимита.",
            )
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.payload())
        self.assertContains(response, "не больше 5 сообщений")
        self.assertEqual(Report.objects.filter(reporter=self.user).count(), DAILY_LIMIT)

    def test_my_reports_shows_only_own_reports(self):
        other = User.objects.create_user(email="other@example.kz", password=PASSWORD, is_email_verified=True)
        Report.objects.create(
            identifier=Identifier.objects.create(type="domain", normalized_value="other-site.kz"),
            category=self.category,
            reporter=other,
            description="Чужое сообщение, которое не должно быть видно.",
        )
        self.client.force_login(self.user)
        self.client.post(self.url, self.payload())

        response = self.client.get(reverse("my-reports"))
        self.assertContains(response, "example.kz")
        self.assertNotContains(response, "other-site.kz")
        self.assertContains(response, "Ожидает модерации")
