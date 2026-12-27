import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class DisputeStatus(models.TextChoices):
    VERIFYING = "verifying", "Ожидает DNS-записи"
    VERIFIED = "verified", "Владение подтверждено"
    ACCEPTED = "accepted", "Принято"
    REJECTED = "rejected", "Отклонено"
    EXPIRED = "expired", "Срок истёк"


ACTIVE_STATUSES = [DisputeStatus.VERIFYING, DisputeStatus.VERIFIED]


class Dispute(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    report = models.ForeignKey("reports.Report", on_delete=models.CASCADE, related_name="disputes")
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disputes",
    )
    statement = models.TextField(max_length=2000)
    token = models.CharField(max_length=32)
    status = models.CharField(max_length=16, choices=DisputeStatus.choices, default=DisputeStatus.VERIFYING)
    expires_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["report"],
                condition=Q(status__in=ACTIVE_STATUSES),
                name="dispute_one_active_per_report",
            ),
            models.CheckConstraint(
                condition=Q(status__in=DisputeStatus.values),
                name="dispute_status_valid",
            ),
        ]

    @property
    def record_name(self):
        return f"_stopscam-verify.{self.report.identifier.normalized_value}"

    @property
    def record_value(self):
        return f"stopscam-verify={self.token}"

    def __str__(self):
        return f"{self.report.identifier} ({self.get_status_display()})"
