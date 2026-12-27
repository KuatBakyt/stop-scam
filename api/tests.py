import io
import re
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path

from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User
from audit.models import AuditLog
from catalog.models import Category
from config.client_ip import client_ip
from disputes.models import Dispute
from reports.flags import FLAGS_PER_HOUR
from reports.models import Evidence, Flag, Report, ReportStatus
from reports.services import DAILY_LIMIT
from reports.workflow import apply_action
from search.models import Identifier

PASSWORD = "very-long-password-1"
NEW_PASSWORD = "another-long-password-2"


def make_user(email, role="user", verified=True):
    return User.objects.create_user(email=email, password=PASSWORD, is_email_verified=verified, role=role)


def jpeg_bytes():
    buffer = io.BytesIO()
    Image.new("RGB", (20, 20), (10, 120, 200)).save(buffer, format="JPEG")
    return buffer.getvalue()


class ApiTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=False)
        self.category = Category.objects.get(code="fake_shop")

    def make_report(self, domain="example.kz", status=ReportStatus.PENDING, reporter=None):
        report = Report.objects.create(
            identifier=Identifier.objects.get_or_create(type="domain", normalized_value=domain)[0],
            category=self.category,
            reporter=reporter,
            description="Описание сообщения для проверки API.",
        )
        if status == ReportStatus.PUBLISHED:
            apply_action(report, make_user(f"mod-{report.pk}@example.kz", role="moderator"), "publish")
            report.refresh_from_db()
        return report

    def report_payload(self, **overrides):
        data = {
            "identifier": "https://WWW.Example.kz/offer",
            "category": "fake_shop",
            "description": "Предоплата за товар, после оплаты магазин перестал отвечать.",
            "confirm_rights": True,
            "accept_rules": True,
        }
        data.update(overrides)
        return data


class AuthApiTests(ApiTestCase):
    def test_register_sends_verification_link_and_hides_existing_accounts(self):
        response = self.client.post(
            reverse("auth-register"),
            {"email": "New@Example.KZ", "password": PASSWORD, "accept_terms": True},
            format="json",
        )
        self.assertEqual(response.status_code, 202)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/verify/", mail.outbox[0].body)
        self.assertTrue(User.objects.filter(email="new@example.kz", is_email_verified=False).exists())

        again = self.client.post(
            reverse("auth-register"),
            {"email": "new@example.kz", "password": PASSWORD, "accept_terms": True},
            format="json",
        )
        self.assertEqual(again.status_code, 202)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(User.objects.filter(email="new@example.kz").count(), 1)

    def test_register_validates_password_and_terms(self):
        response = self.client.post(
            reverse("auth-register"),
            {"email": "x@example.kz", "password": "short1", "accept_terms": True},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.json()["error"]["fields"])

        response = self.client.post(
            reverse("auth-register"),
            {"email": "y@example.kz", "password": PASSWORD, "accept_terms": False},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("accept_terms", response.json()["error"]["fields"])

    def test_verification_token_activates_account(self):
        self.client.post(
            reverse("auth-register"),
            {"email": "verify@example.kz", "password": PASSWORD, "accept_terms": True},
            format="json",
        )
        token = re.search(r"/verify/([^\s]+)", mail.outbox[0].body).group(1)
        response = self.client.post(reverse("auth-verify-email"), {"token": token}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.get(email="verify@example.kz").is_email_verified)

    def test_invalid_verification_token_is_rejected(self):
        response = self.client.post(reverse("auth-verify-email"), {"token": "not-a-token"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_login_and_me(self):
        make_user("user@example.kz")
        response = self.client.post(
            reverse("auth-login"), {"email": "USER@example.kz", "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["email"], "user@example.kz")

        me = self.client.get(reverse("auth-me")).json()
        self.assertTrue(me["user"]["is_email_verified"])

    def test_wrong_password_is_rejected(self):
        make_user("user@example.kz")
        response = self.client.post(
            reverse("auth-login"), {"email": "user@example.kz", "password": "wrong-password-1"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(self.client.get(reverse("auth-me")).json()["user"])

    def test_login_is_locked_after_repeated_failures(self):
        make_user("lock@example.kz")
        for _ in range(5):
            self.client.post(reverse("auth-login"), {"email": "lock@example.kz", "password": "wrong-password-1"}, format="json")
        response = self.client.post(
            reverse("auth-login"), {"email": "lock@example.kz", "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"]["code"], "rate_limited")

    def test_logout_clears_session(self):
        make_user("logout@example.kz")
        self.client.post(reverse("auth-login"), {"email": "logout@example.kz", "password": PASSWORD}, format="json")
        self.client.post(reverse("auth-logout"))
        self.assertIsNone(self.client.get(reverse("auth-me")).json()["user"])

    def test_password_reset_flow(self):
        user = make_user("reset@example.kz")
        self.client.post(reverse("auth-password-reset"), {"email": "reset@example.kz"}, format="json")
        self.assertEqual(len(mail.outbox), 1)
        match = re.search(r"uid=([^&\s]+)&token=([^\s]+)", mail.outbox[0].body)
        uid, token = match.group(1), match.group(2)

        response = self.client.post(
            reverse("auth-password-reset-confirm"),
            {"uid": uid, "token": token, "password": NEW_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password(NEW_PASSWORD))

        reused = self.client.post(
            reverse("auth-password-reset-confirm"),
            {"uid": uid, "token": token, "password": "third-long-password-3"},
            format="json",
        )
        self.assertEqual(reused.status_code, 400)

    def test_password_reset_for_unknown_email_sends_nothing(self):
        response = self.client.post(reverse("auth-password-reset"), {"email": "nobody@example.kz"}, format="json")
        self.assertEqual(response.status_code, 202)
        self.assertEqual(len(mail.outbox), 0)


class ReportApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        override = override_settings(PRIVATE_MEDIA_ROOT=Path(self.media))
        override.enable()
        self.addCleanup(override.disable)
        self.sender = make_user("sender@example.kz")

    def test_anonymous_cannot_submit(self):
        response = self.client.post(reverse("report-create"), self.report_payload(), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Report.objects.exists())

    def test_unverified_user_cannot_submit(self):
        self.client.force_authenticate(make_user("new@example.kz", verified=False))
        response = self.client.post(reverse("report-create"), self.report_payload(), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Report.objects.exists())

    def test_valid_domain_report_is_pending_and_not_in_search(self):
        self.client.force_authenticate(self.sender)
        response = self.client.post(reverse("report-create"), self.report_payload(loss_amount="45000"), format="json")
        self.assertEqual(response.status_code, 201)
        report = Report.objects.get()
        self.assertEqual(report.status, ReportStatus.PENDING)
        self.assertEqual(report.identifier.normalized_value, "example.kz")
        self.assertTrue(AuditLog.objects.filter(action="report.create", object_id=report.pk).exists())

        search = self.client.get(reverse("search"), {"q": "example.kz"}).json()
        self.assertEqual(search["result"]["status"], "not_found")

    def test_phone_is_not_accepted(self):
        self.client.force_authenticate(self.sender)
        response = self.client.post(reverse("report-create"), self.report_payload(identifier="+7 700 123 45 67"), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("identifier", response.json()["error"]["fields"])
        self.assertFalse(Report.objects.exists())

    def test_sensitive_data_blocks_submission(self):
        self.client.force_authenticate(self.sender)
        response = self.client.post(
            reverse("report-create"),
            self.report_payload(description="Мой ИИН 900101300123, переведите деньги."),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Report.objects.exists())

    def test_future_event_date_and_negative_loss_are_rejected(self):
        self.client.force_authenticate(self.sender)
        future = (timezone.localdate() + timedelta(days=2)).isoformat()
        response = self.client.post(reverse("report-create"), self.report_payload(event_date=future), format="json")
        self.assertEqual(response.status_code, 400)
        response = self.client.post(reverse("report-create"), self.report_payload(loss_amount="-10"), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Report.objects.exists())

    def test_daily_limit_is_enforced(self):
        for index in range(DAILY_LIMIT):
            self.make_report(domain=f"site{index}.kz", reporter=self.sender)
        self.client.force_authenticate(self.sender)
        response = self.client.post(reverse("report-create"), self.report_payload(), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Report.objects.filter(reporter=self.sender).count(), DAILY_LIMIT)

    def test_multipart_upload_stores_clean_evidence_privately(self):
        self.client.force_authenticate(self.sender)
        photo = SimpleUploadedFile("photo.jpg", jpeg_bytes(), content_type="image/jpeg")
        response = self.client.post(
            reverse("report-create"),
            {
                "identifier": "example.kz",
                "category": "fake_shop",
                "description": "Оплатил заказ, товар не пришёл.",
                "confirm_rights": "true",
                "accept_rules": "true",
                "evidence": photo,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, 201)
        evidence = Evidence.objects.get()
        self.assertTrue((Path(self.media) / evidence.storage_key).exists())

    def test_fake_upload_creates_nothing(self):
        self.client.force_authenticate(self.sender)
        fake = SimpleUploadedFile("fake.jpg", b"not an image", content_type="image/jpeg")
        response = self.client.post(
            reverse("report-create"),
            {
                "identifier": "example.kz",
                "category": "fake_shop",
                "description": "Оплатил заказ, товар не пришёл.",
                "confirm_rights": "true",
                "accept_rules": "true",
                "evidence": fake,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Report.objects.exists())

    def test_my_reports_lists_only_own(self):
        self.make_report(domain="mine.kz", reporter=self.sender)
        self.make_report(domain="other.kz", reporter=make_user("other@example.kz"))
        self.client.force_authenticate(self.sender)
        data = self.client.get(reverse("my-reports")).json()
        self.assertEqual([item["identifier"] for item in data], ["mine.kz"])

    def test_public_report_hidden_until_published(self):
        report = self.make_report(domain="shop.kz")
        response = self.client.get(reverse("report-detail", args=[report.slug]))
        self.assertEqual(response.status_code, 404)

        apply_action(report, make_user("mod@example.kz", role="moderator"), "publish")
        response = self.client.get(reverse("report-detail", args=[report.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["identifier"], "shop.kz")


class FlagApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.report = self.make_report(domain="flagged.kz", status=ReportStatus.PUBLISHED)

    def url(self):
        return reverse("report-flag", args=[self.report.slug])

    def test_anonymous_flag_is_stored_hashed(self):
        response = self.client.post(self.url(), {"reason": "spam", "comment": "Реклама"}, format="json", REMOTE_ADDR="10.0.0.1")
        self.assertEqual(response.status_code, 202)
        flag = Flag.objects.get()
        self.assertIsNone(flag.reporter)
        self.assertNotIn("10.0.0.1", flag.ip_hash)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, ReportStatus.PUBLISHED)

    def test_honeypot_is_silently_dropped(self):
        self.client.post(self.url(), {"reason": "spam", "website": "http://bot.example"}, format="json")
        self.assertFalse(Flag.objects.exists())

    def test_rate_limit_per_ip(self):
        for _ in range(FLAGS_PER_HOUR + 2):
            self.client.post(self.url(), {"reason": "spam"}, format="json", REMOTE_ADDR="10.0.0.2")
        self.assertEqual(Flag.objects.count(), FLAGS_PER_HOUR)

    def test_pending_report_cannot_be_flagged(self):
        pending = self.make_report(domain="pending.kz")
        response = self.client.post(reverse("report-flag", args=[pending.slug]), {"reason": "spam"}, format="json")
        self.assertEqual(response.status_code, 404)


class FakeRequest:
    def __init__(self, remote, forwarded=""):
        self.META = {"REMOTE_ADDR": remote}
        if forwarded:
            self.META["HTTP_X_FORWARDED_FOR"] = forwarded


class ClientIpTests(TestCase):
    def test_direct_connection_uses_remote_address(self):
        self.assertEqual(client_ip(FakeRequest("198.51.100.7", "203.0.113.5")), "198.51.100.7")

    def test_trusted_proxy_passes_real_client(self):
        self.assertEqual(client_ip(FakeRequest("127.0.0.1", "203.0.113.5")), "203.0.113.5")

    def test_spoofed_leftmost_entry_is_ignored(self):
        self.assertEqual(client_ip(FakeRequest("127.0.0.1", "10.9.9.9, 203.0.113.5")), "203.0.113.5")

    def test_missing_header_falls_back_to_proxy(self):
        self.assertEqual(client_ip(FakeRequest("127.0.0.1")), "127.0.0.1")


class FlagRateLimitBehindProxyTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.report = self.make_report(domain="proxied.kz", status=ReportStatus.PUBLISHED)

    def test_each_client_behind_proxy_gets_own_limit(self):
        url = reverse("report-flag", args=[self.report.slug])
        for _ in range(FLAGS_PER_HOUR):
            self.client.post(url, {"reason": "spam"}, format="json", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="203.0.113.5")
        blocked = self.client.post(url, {"reason": "spam"}, format="json", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="203.0.113.5")
        self.assertEqual(blocked.status_code, 429)

        other = self.client.post(url, {"reason": "spam"}, format="json", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="203.0.113.6")
        self.assertEqual(other.status_code, 202)


class DisputeApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user("owner@example.kz")
        self.report = self.make_report(domain="ourshop.kz", status=ReportStatus.PUBLISHED)

    def test_owner_starts_dispute_and_checks_dns(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("dispute-start", args=[self.report.slug]),
            {"statement": "Это наш сайт, сообщение относится к старому адресу."},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        dispute_id = response.json()["id"]
        record_value = response.json()["record_value"]

        from unittest import mock

        with mock.patch("disputes.services.resolve_txt", return_value=[record_value]):
            check = self.client.post(reverse("dispute-check", args=[dispute_id]))
        self.assertEqual(check.json()["status"], "verified")
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, ReportStatus.DISPUTED)

    def test_other_users_cannot_see_dispute(self):
        dispute = Dispute.objects.create(
            report=self.report,
            requester=self.owner,
            statement="Описание оспаривания для проверки доступа.",
            token="abc",
            expires_at=timezone.now() + timedelta(days=1),
        )
        self.client.force_authenticate(make_user("stranger@example.kz"))
        response = self.client.get(reverse("dispute-detail", args=[dispute.pk]))
        self.assertEqual(response.status_code, 404)


class ModerationApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        override = override_settings(PRIVATE_MEDIA_ROOT=Path(self.media))
        override.enable()
        self.addCleanup(override.disable)
        self.sender = make_user("sender@example.kz")
        self.moderator = make_user("mod@example.kz", role="moderator")
        self.report = self.make_report(domain="shop.kz", reporter=self.sender)

    def test_ordinary_user_cannot_open_queue(self):
        self.client.force_authenticate(self.sender)
        self.assertEqual(self.client.get(reverse("moderation-queue")).status_code, 403)

    def test_anonymous_cannot_open_queue(self):
        self.assertEqual(self.client.get(reverse("moderation-queue")).status_code, 403)

    def test_moderator_sees_queue_and_publishes(self):
        self.client.force_authenticate(self.moderator)
        queue = self.client.get(reverse("moderation-queue")).json()
        self.assertEqual(len(queue), 1)

        response = self.client.post(
            reverse("moderation-action", args=[self.report.pk]), {"action": "publish"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, ReportStatus.PUBLISHED)
        self.assertTrue(AuditLog.objects.filter(action="report.publish", object_id=self.report.pk).exists())

    def test_moderator_cannot_moderate_own_report(self):
        own = self.make_report(domain="own.kz", reporter=self.moderator)
        self.client.force_authenticate(self.moderator)
        response = self.client.post(reverse("moderation-action", args=[own.pk]), {"action": "publish"}, format="json")
        self.assertEqual(response.status_code, 400)
        own.refresh_from_db()
        self.assertEqual(own.status, ReportStatus.PENDING)

    def test_reject_requires_reason(self):
        self.client.force_authenticate(self.moderator)
        response = self.client.post(
            reverse("moderation-action", args=[self.report.pk]), {"action": "reject", "reason": "  "}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, ReportStatus.PENDING)

    def test_hidden_report_disappears_from_public_api(self):
        apply_action(self.report, self.moderator, "publish")
        self.client.force_authenticate(self.moderator)
        self.client.post(
            reverse("moderation-action", args=[self.report.pk]),
            {"action": "hide", "reason": "Жалобы подтвердились"},
            format="json",
        )
        self.client.force_authenticate(None)
        response = self.client.get(reverse("report-detail", args=[self.report.slug]))
        self.assertEqual(response.status_code, 404)

    def test_evidence_is_served_only_to_moderators_and_logged(self):
        (Path(self.media) / "receipt.pdf").write_bytes(b"%PDF-1.4\n")
        evidence = Evidence.objects.create(
            report=self.report,
            storage_key="receipt.pdf",
            mime_type="application/pdf",
            size_bytes=9,
            sha256="0" * 64,
            delete_after=timezone.now(),
        )
        url = reverse("moderation-evidence", args=[evidence.pk])

        self.client.force_authenticate(self.sender)
        self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_authenticate(self.moderator)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertTrue(AuditLog.objects.filter(action="evidence.view", object_id=evidence.pk).exists())
