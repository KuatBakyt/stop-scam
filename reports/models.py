import secrets
import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class ReportStatus(models.TextChoices):
    PENDING = "pending", "Ожидает модерации"
    IN_REVIEW = "in_review", "На проверке"
    PUBLISHED = "published", "Опубликовано"
    DISPUTED = "disputed", "Оспаривается"
    HIDDEN = "hidden", "Скрыто на время проверки"
    REJECTED = "rejected", "Отклонено"
    ARCHIVED = "archived", "Архив"


PUBLIC_STATUSES = (ReportStatus.PUBLISHED, ReportStatus.DISPUTED)


def generate_slug():
    return secrets.token_urlsafe(16)


class Report(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.CharField(max_length=24, unique=True, default=generate_slug, editable=False)
    identifier = models.ForeignKey(
        "search.Identifier",
        on_delete=models.PROTECT,
        related_name="reports",
    )
    category = models.ForeignKey(
        "catalog.Category",
        on_delete=models.PROTECT,
        related_name="reports",
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reports",
    )
    description = models.CharField(max_length=2000)
    event_date = models.DateField(null=True, blank=True)
    loss_amount_kzt = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=24, choices=ReportStatus.choices, default=ReportStatus.PENDING)
    hidden_reason = models.CharField(max_length=255, null=True, blank=True)
    moderated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="moderated_reports",
    )
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["identifier", "status", "-published_at"], name="report_identifier_status_idx"),
            models.Index(fields=["status", "created_at"], name="report_status_created_idx"),
            models.Index(fields=["category", "created_at"], name="report_category_created_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(description__regex=r"^.{10,}$"),
                name="report_description_length",
            ),
            models.CheckConstraint(
                condition=Q(status__in=ReportStatus.values),
                name="report_status_valid",
            ),
            models.CheckConstraint(
                condition=~Q(status=ReportStatus.PUBLISHED) | Q(published_at__isnull=False),
                name="report_published_has_date",
            ),
            models.CheckConstraint(
                condition=Q(loss_amount_kzt__isnull=True) | Q(loss_amount_kzt__gte=0),
                name="report_loss_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(moderated_by__isnull=True) | Q(reporter__isnull=True) | ~Q(moderated_by=F("reporter")),
                name="report_moderator_not_reporter",
            ),
        ]

    def __str__(self):
        return f"{self.identifier} ({self.get_status_display()})"


class Evidence(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="evidence")
    storage_key = models.CharField(max_length=128, unique=True)
    mime_type = models.CharField(max_length=64)
    size_bytes = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    delete_after = models.DateTimeField()

    class Meta:
        ordering = ["uploaded_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(mime_type__in=["image/jpeg", "image/png", "application/pdf"]),
                name="evidence_mime_allowed",
            ),
            models.CheckConstraint(
                condition=Q(size_bytes__lte=10 * 1024 * 1024),
                name="evidence_size_limit",
            ),
        ]

    def __str__(self):
        return self.storage_key


class Flag(models.Model):
    class Reason(models.TextChoices):
        INACCURATE = "inaccurate", "Неточная информация"
        PERSONAL_DATA = "personal_data", "Есть личные данные"
        SPAM = "spam", "Спам или реклама"
        OTHER = "other", "Другое"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="flags")
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="flags",
    )
    reason = models.CharField(max_length=32, choices=Reason.choices)
    comment = models.CharField(max_length=500, blank=True)
    ip_hash = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["report", "created_at"], name="flag_report_created_idx")]

    def __str__(self):
        return f"{self.report_id} · {self.get_reason_display()}"


class ModerationAction(models.Model):
    class Action(models.TextChoices):
        PUBLISH = "publish", "Опубликовать"
        REJECT = "reject", "Отклонить"
        HIDE = "hide", "Скрыть"
        UNHIDE = "unhide", "Вернуть в публикацию"
        REQUEST_INFO = "request_info", "Запросить уточнение"
        DISPUTE_ACCEPT = "dispute_accept", "Оспаривание принято"
        DISPUTE_REJECT = "dispute_reject", "Оспаривание отклонено"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    moderator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="moderation_actions",
    )
    report = models.ForeignKey(
        Report,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="moderation_actions",
    )
    action = models.CharField(max_length=32, choices=Action.choices)
    reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["report", "created_at"], name="modaction_report_created_idx")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Решения модераторов нельзя изменять.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("Решения модераторов нельзя удалять.")

    def __str__(self):
        return f"{self.get_action_display()} · {self.created_at:%d.%m.%Y %H:%M}"
