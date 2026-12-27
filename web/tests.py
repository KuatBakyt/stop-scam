from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import Category
from reports.models import Report, ReportStatus
from search.models import Identifier


class PublicPagesTests(TestCase):
    def setUp(self):
        self.domain = Identifier.objects.create(type="domain", normalized_value="example.com")
        self.category = Category.objects.get(code="fake_shop")

    def make_report(self, status):
        return Report.objects.create(
            identifier=self.domain,
            category=self.category,
            description="Описание сообщения для теста.",
            status=status,
            published_at=timezone.now() if status == ReportStatus.PUBLISHED else None,
        )

    def test_home_shows_search_and_categories(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="q"')
        self.assertContains(response, "Поддельный магазин")
        self.assertContains(response, "Сообщения пользователей не являются установленным фактом")

    def test_search_page_shows_published_summary(self):
        self.make_report(ReportStatus.PUBLISHED)
        self.make_report(ReportStatus.PUBLISHED)
        response = self.client.get(reverse("search-page"), {"q": "https://www.example.com/offer"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Опубликовано сообщений:")
        self.assertContains(response, "<strong>2</strong>")
        self.assertContains(response, "example.com")

    def test_search_page_hides_unpublished_reports(self):
        self.make_report(ReportStatus.PENDING)
        response = self.client.get(reverse("search-page"), {"q": "example.com"})
        self.assertContains(response, "Опубликованных сообщений не найдено.")
        self.assertNotContains(response, "Опубликовано сообщений:")

    def test_search_page_is_not_indexed(self):
        response = self.client.get(reverse("search-page"), {"q": "example.com"})
        self.assertContains(response, 'content="noindex"')

    def test_search_page_shows_error_for_short_query(self):
        response = self.client.get(reverse("search-page"), {"q": "ab"})
        self.assertContains(response, "Введите от 3 до 255 символов.")

    def test_search_page_shows_unsupported_for_phone(self):
        response = self.client.get(reverse("search-page"), {"q": "+7 700 123 45 67"})
        self.assertContains(response, "Проверка этого типа пока недоступна.")

    def test_search_page_without_query_renders_form(self):
        response = self.client.get(reverse("search-page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="q"')
