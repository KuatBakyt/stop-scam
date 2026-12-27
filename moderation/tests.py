import shutil
import tempfile
from pathlib import Path

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from audit.models import AuditLog
from catalog.models import Category
from reports.models import Evidence, Report, ReportStatus
from reports.workflow import WorkflowError, apply_action
from search.models import Identifier

PASSWORD = "very-long-password-1"


class ModerationTests(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        override = override_settings(PRIVATE_MEDIA_ROOT=Path(self.media))
        override.enable()
        self.addCleanup(override.disable)

        self.sender = User.objects.create_user(email="sender@example.kz", password=PASSWORD, is_email_verified=True)
        self.moderator = User.objects.create_user(
            email="mod@example.kz", password=PASSWORD, is_email_verified=True, role="moderator"
        )
        self.category = Category.objects.get(code="fake_shop")
        self.report = Report.objects.create(
            identifier=Identifier.objects.create(type="domain", normalized_value="shop.kz"),
            category=self.category,
            reporter=self.sender,
            description="Оплатил, товар не пришёл.",
        )

    def test_ordinary_user_cannot_open_queue(self):
        self.client.force_login(self.sender)
        self.assertEqual(self.client.get(reverse("moderation-queue")).status_code, 403)

    def test_anonymous_is_redirected_to_login(self):
        response = self.client.get(reverse("moderation-queue"))
        self.assertEqual(response.status_code, 302)

    def test_moderator_publishes_and_report_becomes_public(self):
        self.client.force_login(self.moderator)
        response = self.client.post(
            reverse("moderation-report", args=[self.report.pk]),
            {"action": "publish", "reason": ""},
        )
        self.assertRedirects(response, reverse("moderation-report", args=[self.report.pk]))

        self.report.refresh_from_db()
        self.assertEqual(self.report.status, ReportStatus.PUBLISHED)
        self.assertIsNotNone(self.report.published_at)
        self.assertEqual(self.report.moderated_by, self.moderator)
        self.assertTrue(AuditLog.objects.filter(action="report.publish", object_id=self.report.pk).exists())

        self.client.logout()
        self.assertContains(self.client.get(reverse("report-detail", args=[self.report.slug])), "shop.kz")

    def test_moderator_cannot_moderate_own_report(self):
        own = Report.objects.create(
            identifier=Identifier.objects.create(type="domain", normalized_value="own.kz"),
            category=self.category,
            reporter=self.moderator,
            description="Своё сообщение модератора.",
        )
        with self.assertRaises(WorkflowError):
            apply_action(own, self.moderator, "publish")
        own.refresh_from_db()
        self.assertEqual(own.status, ReportStatus.PENDING)

    def test_reject_requires_reason(self):
        self.client.force_login(self.moderator)
        response = self.client.post(
            reverse("moderation-report", args=[self.report.pk]),
            {"action": "reject", "reason": "   "},
        )
        self.assertContains(response, "Укажите причину.")
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, ReportStatus.PENDING)

    def test_hide_moves_published_report_out_of_public_view(self):
        apply_action(self.report, self.moderator, "publish")
        apply_action(self.report, self.moderator, "hide", "Жалобы подтвердились")
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, ReportStatus.HIDDEN)
        self.assertEqual(self.report.hidden_reason, "Жалобы подтвердились")

        response = self.client.get(reverse("report-detail", args=[self.report.slug]))
        self.assertEqual(response.status_code, 404)

    def test_invalid_transition_is_rejected(self):
        with self.assertRaises(WorkflowError):
            apply_action(self.report, self.moderator, "unhide")

    def test_evidence_is_served_only_to_moderators_and_logged(self):
        evidence_file = Path(self.media) / "receipt.pdf"
        evidence_file.write_bytes(b"%PDF-1.4\n")
        evidence = Evidence.objects.create(
            report=self.report,
            storage_key="receipt.pdf",
            mime_type="application/pdf",
            size_bytes=9,
            sha256="0" * 64,
            delete_after=timezone.now(),
        )
        url = reverse("moderation-evidence", args=[evidence.pk])

        self.client.force_login(self.sender)
        self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_login(self.moderator)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertTrue(AuditLog.objects.filter(action="evidence.view", object_id=evidence.pk).exists())
