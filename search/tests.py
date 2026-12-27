from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import Category
from reports.models import Report, ReportStatus
from search.models import Identifier, IdentifierType
from search.normalization import InvalidDomain, detect_type, normalize_domain


class NormalizeDomainTests(TestCase):
    def test_variants_map_to_one_domain(self):
        for raw in [
            "example.com",
            "Example.com",
            "https://example.com/path?x=1",
            "www.example.com",
            "HTTP://WWW.Example.com:8080/",
            "example.com.",
            "  example.com  ",
            "https://user:secret@example.com/offer",
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(normalize_domain(raw), "example.com")

    def test_invalid_values_are_rejected(self):
        for raw in ["", "   ", "localhost", "1.2.3.4", "http://", "exa mple.com", "example..com"]:
            with self.subTest(raw=raw):
                with self.assertRaises(InvalidDomain):
                    normalize_domain(raw)

    def test_punycode_tld_is_accepted(self):
        self.assertEqual(normalize_domain("Example.xn--p1ai"), "example.xn--p1ai")


class DetectTypeTests(TestCase):
    def test_types(self):
        self.assertEqual(detect_type("example.com"), IdentifierType.DOMAIN)
        self.assertEqual(detect_type("https://example.com/x"), IdentifierType.DOMAIN)
        self.assertEqual(detect_type("+7 700 123 45 67"), IdentifierType.PHONE)
        self.assertEqual(detect_type("owner@example.kz"), IdentifierType.EMAIL)
        self.assertEqual(detect_type("@scam_user"), IdentifierType.USERNAME)
        self.assertIsNone(detect_type("!!"))


class SearchApiTests(TestCase):
    def setUp(self):
        self.domain = Identifier.objects.create(type="domain", normalized_value="example.com")
        self.shop = Category.objects.get(code="fake_shop")
        self.prepay = Category.objects.get(code="prepayment")

    def make_report(self, status, category=None, identifier=None):
        return Report.objects.create(
            identifier=identifier or self.domain,
            category=category or self.shop,
            description="Описание сообщения для теста.",
            status=status,
            published_at=timezone.now() if status == ReportStatus.PUBLISHED else None,
        )

    def search(self, q):
        return self.client.get(reverse("search"), {"q": q})

    def test_not_found_has_disclaimer(self):
        response = self.search("unknown.org")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["result"]["status"], "not_found")
        self.assertIn("не означает, что сайт безопасен", response.json()["result"]["disclaimer"])

    def test_unpublished_reports_are_hidden(self):
        for status in [ReportStatus.PENDING, ReportStatus.IN_REVIEW, ReportStatus.HIDDEN, ReportStatus.REJECTED]:
            self.make_report(status)
        response = self.search("example.com")
        self.assertEqual(response.json()["result"]["status"], "not_found")

    def test_published_reports_are_counted_by_category(self):
        self.make_report(ReportStatus.PUBLISHED, category=self.shop)
        self.make_report(ReportStatus.PUBLISHED, category=self.shop)
        self.make_report(ReportStatus.PUBLISHED, category=self.prepay)
        self.make_report(ReportStatus.PENDING, category=self.prepay)

        body = self.search("https://WWW.example.com/offer").json()

        self.assertEqual(body["query"], {"type": "domain", "normalized": "example.com"})
        self.assertEqual(body["result"]["status"], "found")
        self.assertEqual(body["result"]["published_count"], 3)
        self.assertEqual(
            body["result"]["categories"],
            [
                {"code": "fake_shop", "name": "Поддельный магазин", "count": 2},
                {"code": "prepayment", "name": "Предоплата", "count": 1},
            ],
        )
        self.assertIn("не являются установленным фактом", body["result"]["disclaimer"])

    def test_personal_identifiers_are_unsupported_in_phase_zero(self):
        self.make_report(ReportStatus.PUBLISHED)
        response = self.search("+7 700 123 45 67")
        body = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["query"], {"type": "phone", "normalized": None})
        self.assertEqual(body["result"]["status"], "unsupported")

    def test_short_query_returns_error_format(self):
        response = self.search("ab")
        self.assertEqual(response.status_code, 400)
        error = response.json()["error"]
        self.assertEqual(error["code"], "validation_error")
        self.assertIn("q", error["fields"])
        self.assertTrue(error["request_id"])

    def test_unrecognized_query_is_rejected(self):
        response = self.search("!!!!")
        self.assertEqual(response.status_code, 400)


class CategoriesApiTests(TestCase):
    def test_lists_seeded_active_categories(self):
        response = self.client.get(reverse("categories"))
        self.assertEqual(response.status_code, 200)
        codes = [item["code"] for item in response.json()]
        self.assertEqual(codes[0], "prepayment")
        self.assertIn("fake_shop", codes)


class ReportConstraintTests(TestCase):
    def test_published_report_requires_published_at(self):
        identifier = Identifier.objects.create(type="domain", normalized_value="example.net")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Report.objects.create(
                identifier=identifier,
                category=Category.objects.get(code="other"),
                description="Достаточно длинное описание.",
                status=ReportStatus.PUBLISHED,
                published_at=None,
            )

    def test_description_must_be_at_least_ten_characters(self):
        identifier = Identifier.objects.create(type="domain", normalized_value="example.net")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Report.objects.create(
                identifier=identifier,
                category=Category.objects.get(code="other"),
                description="short",
            )
