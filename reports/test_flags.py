from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import Category
from search.models import Identifier

from .flags import FLAGS_PER_HOUR
from .models import Flag, Report, ReportStatus


class FlagTests(TestCase):
    def setUp(self):
        cache.clear()
        self.category = Category.objects.get(code="fake_shop")
        self.identifier = Identifier.objects.create(type="domain", normalized_value="flagged.kz")
        self.report = Report.objects.create(
            identifier=self.identifier,
            category=self.category,
            description="Описание опубликованного сообщения.",
            status=ReportStatus.PUBLISHED,
            published_at=timezone.now(),
        )

    def flag_url(self, report=None):
        return reverse("report-flag", args=[(report or self.report).slug])

    def test_anonymous_flag_is_stored_with_hashed_ip(self):
        self.client.post(self.flag_url(), {"reason": "spam", "comment": "Реклама"}, REMOTE_ADDR="10.0.0.1")
        flag = Flag.objects.get()
        self.assertIsNone(flag.reporter)
        self.assertEqual(len(flag.ip_hash), 64)
        self.assertNotIn("10.0.0.1", flag.ip_hash)
        self.assertEqual(self.report.status, ReportStatus.PUBLISHED)

    def test_flag_does_not_hide_report(self):
        self.client.post(self.flag_url(), {"reason": "inaccurate"})
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, ReportStatus.PUBLISHED)

    def test_pending_report_cannot_be_flagged(self):
        pending = Report.objects.create(
            identifier=self.identifier,
            category=self.category,
            description="Ещё не опубликовано, жалоба не нужна.",
        )
        response = self.client.post(self.flag_url(pending), {"reason": "spam"})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Flag.objects.exists())

    def test_honeypot_is_silently_dropped(self):
        self.client.post(self.flag_url(), {"reason": "spam", "website": "http://bot.example"})
        self.assertFalse(Flag.objects.exists())

    def test_rate_limit_per_ip(self):
        for _ in range(FLAGS_PER_HOUR + 2):
            self.client.post(self.flag_url(), {"reason": "spam"}, REMOTE_ADDR="10.0.0.2")
        self.assertEqual(Flag.objects.count(), FLAGS_PER_HOUR)

    def test_public_page_shows_published_report(self):
        response = self.client.get(reverse("report-detail", args=[self.report.slug]))
        self.assertContains(response, "flagged.kz")
        self.assertContains(response, 'content="noindex"')

    def test_public_page_hides_unpublished_report(self):
        pending = Report.objects.create(
            identifier=self.identifier,
            category=self.category,
            description="Скрытое сообщение для теста.",
        )
        response = self.client.get(reverse("report-detail", args=[pending.slug]))
        self.assertEqual(response.status_code, 404)
