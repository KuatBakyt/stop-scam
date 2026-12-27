import uuid

from django.db import DatabaseError, transaction
from django.test import TestCase

from .models import AuditLog, ImmutableRecordError, record_event


class AuditLogImmutabilityTests(TestCase):
    def setUp(self):
        self.entry = record_event(
            action="report.publish",
            object_type="report",
            object_id=uuid.uuid4(),
            metadata={"note": "тест"},
        )

    def test_model_save_of_existing_record_is_rejected(self):
        self.entry.action = "report.hide"
        with self.assertRaises(ImmutableRecordError):
            self.entry.save()

    def test_model_delete_is_rejected(self):
        with self.assertRaises(ImmutableRecordError):
            self.entry.delete()

    def test_database_rejects_bulk_update(self):
        with self.assertRaises(DatabaseError), transaction.atomic():
            AuditLog.objects.filter(pk=self.entry.pk).update(action="report.hide")

    def test_database_rejects_bulk_delete(self):
        with self.assertRaises(DatabaseError), transaction.atomic():
            AuditLog.objects.filter(pk=self.entry.pk).delete()

    def test_records_are_kept(self):
        self.assertTrue(AuditLog.objects.filter(pk=self.entry.pk, action="report.publish").exists())
