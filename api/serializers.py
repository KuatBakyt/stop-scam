from django.contrib.auth import password_validation
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework import serializers

from accounts.models import User
from catalog.models import Category
from disputes.models import Dispute
from reports.models import Flag, ModerationAction, Report
from reports.sensitive import SENSITIVE_LABELS, find_sensitive_data
from reports.uploads import validate_uploads
from search.models import IdentifierType
from search.normalization import detect_type, normalize_domain


def user_payload(user):
    from reports.workflow import can_moderate

    return {
        "email": user.email,
        "role": user.role,
        "is_email_verified": user.is_email_verified,
        "is_moderator": can_moderate(user),
    }


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    accept_terms = serializers.BooleanField()

    def validate_email(self, value):
        return value.strip().lower()

    def validate_accept_terms(self, value):
        if not value:
            raise serializers.ValidationError("Нужно принять правила, чтобы зарегистрироваться.")
        return value

    def validate(self, attrs):
        try:
            password_validation.validate_password(attrs["password"], user=User(email=attrs["email"]))
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": list(error.messages)})
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_email(self, value):
        return value.strip().lower()


class VerifyEmailSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=512)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value):
        return value.strip().lower()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        try:
            user_pk = force_str(urlsafe_base64_decode(attrs["uid"]))
            user = User.objects.get(pk=user_pk)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            user = None
        if user is None or not default_token_generator.check_token(user, attrs["token"]):
            raise serializers.ValidationError({"token": ["Ссылка недействительна или устарела."]})
        try:
            password_validation.validate_password(attrs["password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": list(error.messages)})
        attrs["user"] = user
        return attrs


class ReportCreateSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=255)
    category = serializers.SlugRelatedField(
        slug_field="code",
        queryset=Category.objects.filter(is_active=True),
    )
    description = serializers.CharField(min_length=10, max_length=2000)
    event_date = serializers.DateField(required=False, allow_null=True)
    loss_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=0, required=False, allow_null=True
    )
    confirm_rights = serializers.BooleanField()
    accept_rules = serializers.BooleanField()
    evidence = serializers.ListField(child=serializers.FileField(), required=False, default=list)

    def validate_identifier(self, value):
        value = value.strip()
        identifier_type = detect_type(value)
        if identifier_type == IdentifierType.DOMAIN:
            return normalize_domain(value)
        if identifier_type in (IdentifierType.PHONE, IdentifierType.USERNAME, IdentifierType.EMAIL):
            raise serializers.ValidationError(
                "Сообщения о телефонах, username и email пока не принимаются. Укажите адрес сайта."
            )
        raise serializers.ValidationError("Введите адрес сайта, например example.kz.")

    def validate_description(self, value):
        value = value.strip()
        found = find_sensitive_data(value)
        if found:
            names = ", ".join(SENSITIVE_LABELS[item] for item in found)
            raise serializers.ValidationError(f"Уберите из текста: {names}. Такие данные нельзя указывать.")
        return value

    def validate_event_date(self, value):
        if value and value > timezone.localdate():
            raise serializers.ValidationError("Дата события не может быть в будущем.")
        return value

    def validate_confirm_rights(self, value):
        if not value:
            raise serializers.ValidationError("Подтвердите это, чтобы отправить сообщение.")
        return value

    def validate_accept_rules(self, value):
        if not value:
            raise serializers.ValidationError("Нужно принять правила, чтобы отправить сообщение.")
        return value

    def validate_evidence(self, value):
        cleaned, errors = validate_uploads(value)
        if errors:
            raise serializers.ValidationError(errors)
        return cleaned


class FlagCreateSerializer(serializers.Serializer):
    reason = serializers.ChoiceField(choices=Flag.Reason.choices)
    comment = serializers.CharField(required=False, allow_blank=True, max_length=500)
    website = serializers.CharField(required=False, allow_blank=True)


class DisputeCreateSerializer(serializers.Serializer):
    statement = serializers.CharField(min_length=20, max_length=2000)


class DisputeSerializer(serializers.ModelSerializer):
    report_slug = serializers.CharField(source="report.slug", read_only=True)
    identifier = serializers.CharField(source="report.identifier.normalized_value", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    record_name = serializers.ReadOnlyField()
    record_value = serializers.ReadOnlyField()

    class Meta:
        model = Dispute
        fields = [
            "id",
            "report_slug",
            "identifier",
            "status",
            "status_label",
            "statement",
            "record_name",
            "record_value",
            "expires_at",
            "verified_at",
            "decided_at",
            "created_at",
        ]


class PublicReportSerializer(serializers.ModelSerializer):
    identifier = serializers.CharField(source="identifier.normalized_value", read_only=True)
    category = serializers.CharField(source="category.name_ru", read_only=True)
    category_code = serializers.CharField(source="category.code", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    has_evidence = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = [
            "slug",
            "identifier",
            "category",
            "category_code",
            "description",
            "event_date",
            "published_at",
            "status",
            "status_label",
            "has_evidence",
        ]

    def get_has_evidence(self, obj):
        return obj.evidence.exists()


class MyReportSerializer(serializers.ModelSerializer):
    identifier = serializers.CharField(source="identifier.normalized_value", read_only=True)
    category = serializers.CharField(source="category.name_ru", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Report
        fields = ["slug", "identifier", "category", "status", "status_label", "created_at", "published_at"]


class ModerationQueueSerializer(serializers.ModelSerializer):
    identifier = serializers.CharField(source="identifier.normalized_value", read_only=True)
    category = serializers.CharField(source="category.name_ru", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    flags_count = serializers.IntegerField(read_only=True)
    evidence_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Report
        fields = [
            "id",
            "identifier",
            "category",
            "status",
            "status_label",
            "created_at",
            "flags_count",
            "evidence_count",
        ]


class ModerationReportSerializer(serializers.ModelSerializer):
    identifier = serializers.CharField(source="identifier.normalized_value", read_only=True)
    category = serializers.CharField(source="category.name_ru", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    reporter_email = serializers.SerializerMethodField()
    evidence = serializers.SerializerMethodField()
    flags = serializers.SerializerMethodField()
    history = serializers.SerializerMethodField()
    dispute = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = [
            "id",
            "slug",
            "identifier",
            "category",
            "description",
            "event_date",
            "loss_amount_kzt",
            "status",
            "status_label",
            "hidden_reason",
            "created_at",
            "published_at",
            "reporter_email",
            "evidence",
            "flags",
            "history",
            "dispute",
        ]

    def get_reporter_email(self, obj):
        return obj.reporter.email if obj.reporter_id else None

    def get_evidence(self, obj):
        return [
            {
                "id": str(item.id),
                "mime_type": item.mime_type,
                "size_bytes": item.size_bytes,
                "url": f"/api/v1/moderation/evidence/{item.id}/",
            }
            for item in obj.evidence.all()
        ]

    def get_flags(self, obj):
        return [
            {
                "reason": item.get_reason_display(),
                "comment": item.comment,
                "created_at": item.created_at,
            }
            for item in obj.flags.all()[:50]
        ]

    def get_history(self, obj):
        return [
            {
                "action": item.action,
                "action_label": item.get_action_display(),
                "moderator_email": item.moderator.email,
                "reason": item.reason,
                "created_at": item.created_at,
            }
            for item in obj.moderation_actions.select_related("moderator")[:50]
        ]

    def get_dispute(self, obj):
        dispute = obj.disputes.order_by("-created_at").first()
        return DisputeSerializer(dispute).data if dispute else None


class ModerationActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=ModerationAction.Action.choices)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500)
