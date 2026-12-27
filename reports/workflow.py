from django.utils import timezone

from accounts.models import Role
from audit.models import record_event

from .models import ModerationAction, ReportStatus

ACTIONS = {
    ModerationAction.Action.PUBLISH: (ReportStatus.PUBLISHED, {ReportStatus.PENDING, ReportStatus.IN_REVIEW}),
    ModerationAction.Action.REJECT: (ReportStatus.REJECTED, {ReportStatus.PENDING, ReportStatus.IN_REVIEW}),
    ModerationAction.Action.REQUEST_INFO: (ReportStatus.IN_REVIEW, {ReportStatus.PENDING, ReportStatus.IN_REVIEW}),
    ModerationAction.Action.HIDE: (ReportStatus.HIDDEN, {ReportStatus.PUBLISHED, ReportStatus.DISPUTED}),
    ModerationAction.Action.UNHIDE: (ReportStatus.PUBLISHED, {ReportStatus.HIDDEN}),
    ModerationAction.Action.DISPUTE_ACCEPT: (ReportStatus.HIDDEN, {ReportStatus.DISPUTED}),
    ModerationAction.Action.DISPUTE_REJECT: (ReportStatus.PUBLISHED, {ReportStatus.DISPUTED}),
}

REASON_REQUIRED = {
    ModerationAction.Action.REJECT,
    ModerationAction.Action.REQUEST_INFO,
    ModerationAction.Action.HIDE,
    ModerationAction.Action.DISPUTE_ACCEPT,
    ModerationAction.Action.DISPUTE_REJECT,
}

DISPUTE_ACTIONS = {
    ModerationAction.Action.DISPUTE_ACCEPT,
    ModerationAction.Action.DISPUTE_REJECT,
}


class WorkflowError(Exception):
    pass


def can_moderate(user):
    return user.is_authenticated and user.is_active and user.role in (Role.MODERATOR, Role.ADMIN)


def apply_action(report, moderator, action, reason=""):
    if not can_moderate(moderator):
        raise WorkflowError("Нет прав модератора.")
    if action not in ACTIONS:
        raise WorkflowError("Неизвестное действие.")
    if report.reporter_id == moderator.pk:
        raise WorkflowError("Нельзя модерировать собственное сообщение.")

    target, allowed_from = ACTIONS[action]
    if report.status not in allowed_from:
        raise WorkflowError("Это действие недоступно для текущего статуса.")

    reason = reason.strip()
    if action in REASON_REQUIRED and not reason:
        raise WorkflowError("Укажите причину.")

    previous = report.status
    report.status = target
    report.moderated_by = moderator
    if target == ReportStatus.PUBLISHED and report.published_at is None:
        report.published_at = timezone.now()
    report.hidden_reason = reason if target == ReportStatus.HIDDEN else None
    report.save(update_fields=["status", "moderated_by", "published_at", "hidden_reason", "updated_at"])

    ModerationAction.objects.create(moderator=moderator, report=report, action=action, reason=reason)
    record_event(
        f"report.{action}",
        "report",
        report.pk,
        actor_id=moderator.pk,
        metadata={"from": previous, "to": target},
    )
    return report


def mark_disputed(report):
    if report.status != ReportStatus.PUBLISHED:
        return report
    report.status = ReportStatus.DISPUTED
    report.save(update_fields=["status", "updated_at"])
    record_event("report.disputed", "report", report.pk, metadata={"from": ReportStatus.PUBLISHED})
    return report
