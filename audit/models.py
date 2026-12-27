import uuid

from django.db import models


class ImmutableRecordError(RuntimeError):
    pass


class AuditLog(models.Model):
    id = models.BigAutoField(primary_key=True)
    actor_id = models.UUIDField(null=True, blank=True)
    action = models.CharField(max_length=48)
    object_type = models.CharField(max_length=32)
    object_id = models.UUIDField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    ip_hash = models.CharField(max_length=64, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "audit_log"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["object_type", "object_id", "created_at"], name="audit_object_idx"),
            models.Index(fields=["actor_id", "created_at"], name="audit_actor_idx"),
        ]

    def save(self, *args, **kwargs):
        if self._state.adding is False:
            raise ImmutableRecordError("Записи журнала нельзя изменять.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError("Записи журнала нельзя удалять.")


def record_event(action, object_type, object_id=None, actor_id=None, metadata=None, ip_hash=None):
    return AuditLog.objects.create(
        actor_id=actor_id,
        action=action,
        object_type=object_type,
        object_id=object_id if isinstance(object_id, uuid.UUID) or object_id is None else uuid.UUID(str(object_id)),
        metadata=metadata or {},
        ip_hash=ip_hash,
    )
