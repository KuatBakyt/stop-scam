import uuid

from django.db import models
from django.db.models import Q


class IdentifierType(models.TextChoices):
    DOMAIN = "domain", "Домен сайта"
    PHONE = "phone", "Телефон"
    USERNAME = "username", "Username"
    EMAIL = "email", "Email"


class Identifier(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type = models.CharField(max_length=16, choices=IdentifierType.choices)
    normalized_value = models.CharField(max_length=255, null=True, blank=True)
    value_hmac = models.CharField(max_length=64, null=True, blank=True)
    masked_display = models.CharField(max_length=64, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(type__in=IdentifierType.values),
                name="identifier_type_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(type="domain", normalized_value__isnull=False)
                    | (~Q(type="domain") & Q(normalized_value__isnull=True))
                ),
                name="identifier_domain_has_value",
            ),
            models.CheckConstraint(
                condition=(
                    Q(type="domain", value_hmac__isnull=True)
                    | (~Q(type="domain") & Q(value_hmac__isnull=False))
                ),
                name="identifier_personal_has_hmac",
            ),
            models.UniqueConstraint(
                fields=["type", "normalized_value"],
                condition=Q(type="domain"),
                name="identifier_domain_unique",
            ),
            models.UniqueConstraint(
                fields=["type", "value_hmac"],
                condition=~Q(type="domain"),
                name="identifier_personal_hmac_unique",
            ),
        ]

    def __str__(self):
        return self.normalized_value or self.masked_display or str(self.id)
