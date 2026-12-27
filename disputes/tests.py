from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from catalog.models import Category
from reports.models import Report, ReportStatus
from reports.workflow import apply_action
from search.models import Identifier

from .models import Dispute, DisputeStatus
from .services import DisputeError, check_ownership, decide_dispute, start_dispute

PASSWORD = "very-long-password-1"
STATEMENT = "Это наш сайт, сообщение относится к старому адресу."


class DisputeServiceTests(TestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user(email="owner@example.kz", password=PASSWORD, is_email_verified=True)
        self.moderator = User.objects.create_user(
            email="mod@example.kz", password=PASSWORD, is_email_verified=True, role="moderator"
        )
        self.report = Report.objects.create(
            identifier=Identifier.objects.create(type="domain", normalized_value="ourshop.kz"),
            category=Category.objects.get(code="fake_shop"),
            description="Сообщение о нашем сайте.",
        )
        apply_action(self.report, self.moderator, "publish")

    def test_start_dispute_issues_token_and_dns_instructions(self):
        dispute = start_dispute(self.owner, self.report, STATEMENT)
        self.assertEqual(dispute.status, DisputeStatus.VERIFYING)
        self.assertEqual(dispute.record_name, "_stopscam-verify.ourshop.kz")
        self.assertTrue(dispute.record_value.startswith("stopscam-verify="))

    def test_only_one_active_dispute_per_report(self):
        start_dispute(self.owner, self.report, STATEMENT)
        with self.assertRaises(DisputeError):
            start_dispute(self.owner, self.report, STATEMENT)

    def test_dns_record_confirms_ownership_and_marks_report_disputed(self):
        dispute = start_dispute(self.owner, self.report, STATEMENT)
        self.assertTrue(check_ownership(dispute, resolver=lambda name: [dispute.record_value]))
        dispute.refresh_from_db()
        self.report.refresh_from_db()
        self.assertEqual(dispute.status, DisputeStatus.VERIFIED)
        self.assertEqual(self.report.status, ReportStatus.DISPUTED)

    def test_missing_record_keeps_dispute_pending(self):
        dispute = start_dispute(self.owner, self.report, STATEMENT)
        self.assertFalse(check_ownership(dispute, resolver=lambda name: ["unrelated"]))
        dispute.refresh_from_db()
        self.assertEqual(dispute.status, DisputeStatus.VERIFYING)

    def test_expired_dispute_is_marked_expired(self):
        dispute = start_dispute(self.owner, self.report, STATEMENT)
        Dispute.objects.filter(pk=dispute.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
        dispute.refresh_from_db()
        self.assertFalse(check_ownership(dispute, resolver=lambda name: [dispute.record_value]))
        dispute.refresh_from_db()
        self.assertEqual(dispute.status, DisputeStatus.EXPIRED)

    def test_accepted_dispute_hides_report(self):
        dispute = start_dispute(self.owner, self.report, STATEMENT)
        check_ownership(dispute, resolver=lambda name: [dispute.record_value])
        decide_dispute(dispute, self.moderator, accept=True, reason="Владелец подтвердил, сообщение о другом сайте.")
        dispute.refresh_from_db()
        self.report.refresh_from_db()
        self.assertEqual(dispute.status, DisputeStatus.ACCEPTED)
        self.assertEqual(self.report.status, ReportStatus.HIDDEN)

    def test_rejected_dispute_restores_publication(self):
        dispute = start_dispute(self.owner, self.report, STATEMENT)
        check_ownership(dispute, resolver=lambda name: [dispute.record_value])
        decide_dispute(dispute, self.moderator, accept=False, reason="Сайт тот же, сообщение актуально.")
        dispute.refresh_from_db()
        self.report.refresh_from_db()
        self.assertEqual(dispute.status, DisputeStatus.REJECTED)
        self.assertEqual(self.report.status, ReportStatus.PUBLISHED)

    def test_check_disputes_command_confirms_pending(self):
        dispute = start_dispute(self.owner, self.report, STATEMENT)
        with mock.patch("disputes.services.resolve_txt", return_value=[dispute.record_value]):
            out = StringIO()
            call_command("check_disputes", stdout=out)
        dispute.refresh_from_db()
        self.assertEqual(dispute.status, DisputeStatus.VERIFIED)
        self.assertIn("подтверждено: 1", out.getvalue())
