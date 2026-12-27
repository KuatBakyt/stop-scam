from django.contrib.auth import authenticate, login, logout
from django.db import transaction
from django.http import FileResponse, Http404
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.db.models import Count
from rest_framework.exceptions import Throttled, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from accounts import services
from accounts.models import User
from audit.models import record_event
from config.client_ip import client_ip
from disputes.models import ACTIVE_STATUSES, Dispute
from disputes.services import DisputeError, check_ownership, decide_dispute, start_dispute
from reports.flags import flag_allowed, ip_hash
from reports.models import PUBLIC_STATUSES, Evidence, Flag, ModerationAction, Report, ReportStatus
from reports.services import DAILY_LIMIT, create_domain_report, reports_sent_last_day
from reports.uploads import evidence_path, store_evidence
from reports.workflow import DISPUTE_ACTIONS, WorkflowError, apply_action

from .permissions import IsModerator, IsVerifiedUser
from .serializers import (
    DisputeCreateSerializer,
    DisputeSerializer,
    FlagCreateSerializer,
    LoginSerializer,
    ModerationActionSerializer,
    ModerationQueueSerializer,
    ModerationReportSerializer,
    MyReportSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PublicReportSerializer,
    RegisterSerializer,
    ReportCreateSerializer,
    VerifyEmailSerializer,
    user_payload,
)

REGISTER_MESSAGE = "Если адрес можно зарегистрировать, письмо со ссылкой для подтверждения отправлено."
RESET_MESSAGE = "Если аккаунт существует, письмо со ссылкой для смены пароля отправлено."


class CsrfView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"csrfToken": get_token(request)})


class MeView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        if not request.user.is_authenticated:
            return Response({"user": None})
        return Response({"user": user_payload(request.user)})


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        if not User.objects.filter(email=email).exists():
            user = User.objects.create_user(email=email, password=serializer.validated_data["password"])
            record_event("user.register", "user", user.pk)
            services.send_verification_email(user)
        return Response({"detail": REGISTER_MESSAGE}, status=202)


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.user_from_verification_token(serializer.validated_data["token"])
        if user is None:
            raise ValidationError({"token": ["Ссылка недействительна или устарела."]})
        if not user.is_email_verified:
            user.is_email_verified = True
            user.save(update_fields=["is_email_verified"])
            record_event("user.email_verified", "user", user.pk)
        return Response({"detail": "Email подтверждён.", "user": user_payload(user)})


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        key = services.login_throttle_key(email, client_ip(request))
        if services.login_is_locked(key):
            raise Throttled(
                wait=services.LOGIN_LOCK_SECONDS,
                detail="Слишком много неудачных попыток. Попробуйте через 15 минут.",
            )

        user = authenticate(request, username=email, password=serializer.validated_data["password"])
        if user is None or not user.is_active:
            services.record_login_failure(key)
            raise ValidationError("Неверный email или пароль.")

        services.clear_login_failures(key)
        login(request, user)
        return Response({"user": user_payload(user)})


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        logout(request)
        return Response({"detail": "Вы вышли из аккаунта."})


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email=serializer.validated_data["email"], is_active=True).first()
        if user is not None and user.has_usable_password():
            services.send_password_reset_email(user)
        return Response({"detail": RESET_MESSAGE}, status=202)


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        user.set_password(serializer.validated_data["password"])
        user.save(update_fields=["password"])
        return Response({"detail": "Пароль изменён. Теперь можно войти."})


class ReportCreateView(APIView):
    permission_classes = [IsVerifiedUser]

    def post(self, request):
        serializer = ReportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if reports_sent_last_day(request.user) >= DAILY_LIMIT:
            raise ValidationError(f"За сутки можно отправить не больше {DAILY_LIMIT} сообщений. Попробуйте позже.")

        with transaction.atomic():
            report = create_domain_report(
                request.user,
                domain=data["identifier"],
                category=data["category"],
                description=data["description"],
                event_date=data.get("event_date"),
                loss_amount=data.get("loss_amount"),
            )
            store_evidence(report, data.get("evidence", []))

        return Response(
            {
                "slug": report.slug,
                "status": report.status,
                "message": "Сообщение принято и будет проверено модератором. До публикации оно не видно другим пользователям.",
            },
            status=201,
        )


class MyReportsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        reports = Report.objects.filter(reporter=request.user).select_related("identifier", "category")[:100]
        return Response(MyReportSerializer(reports, many=True).data)


class PublicReportView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        report = get_object_or_404(
            Report.objects.select_related("identifier", "category"),
            slug=slug,
            status__in=PUBLIC_STATUSES,
        )
        data = PublicReportSerializer(report).data
        user = request.user
        can_dispute = bool(
            user.is_authenticated
            and user.is_email_verified
            and report.identifier.type == "domain"
            and not Dispute.objects.filter(report=report, status__in=ACTIVE_STATUSES).exists()
        )
        data["can_dispute"] = can_dispute
        return Response(data)


class ReportFlagView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, slug):
        serializer = FlagCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report = get_object_or_404(Report, slug=slug, status__in=PUBLIC_STATUSES)
        accepted = {"detail": "Жалоба принята. Публикация не изменяется автоматически."}

        if serializer.validated_data.get("website"):
            return Response(accepted, status=202)

        hashed = ip_hash(client_ip(request))
        if not flag_allowed(hashed):
            raise Throttled(detail="Слишком много жалоб с вашего адреса. Попробуйте позже.")

        Flag.objects.create(
            report=report,
            reporter=request.user if request.user.is_authenticated else None,
            reason=serializer.validated_data["reason"],
            comment=serializer.validated_data.get("comment", ""),
            ip_hash=hashed,
        )
        return Response(accepted, status=202)


class DisputeStartView(APIView):
    permission_classes = [IsVerifiedUser]

    def post(self, request, slug):
        report = get_object_or_404(
            Report.objects.select_related("identifier"),
            slug=slug,
            status__in=PUBLIC_STATUSES,
        )
        serializer = DisputeCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            dispute = start_dispute(request.user, report, serializer.validated_data["statement"])
        except DisputeError as error:
            raise ValidationError(str(error))
        return Response(DisputeSerializer(dispute).data, status=201)


class DisputeDetailView(APIView):
    permission_classes = [IsVerifiedUser]

    def get(self, request, pk):
        dispute = get_object_or_404(
            Dispute.objects.select_related("report__identifier"),
            pk=pk,
            requester=request.user,
        )
        return Response(DisputeSerializer(dispute).data)


class DisputeCheckView(APIView):
    permission_classes = [IsVerifiedUser]

    def post(self, request, pk):
        dispute = get_object_or_404(
            Dispute.objects.select_related("report__identifier"),
            pk=pk,
            requester=request.user,
        )
        verified = check_ownership(dispute)
        data = DisputeSerializer(dispute).data
        data["verified"] = verified
        return Response(data)


class ModerationQueueView(APIView):
    permission_classes = [IsModerator]

    def get(self, request):
        reports = (
            Report.objects.filter(status__in=[ReportStatus.PENDING, ReportStatus.IN_REVIEW, ReportStatus.DISPUTED])
            .select_related("identifier", "category")
            .annotate(flags_count=Count("flags", distinct=True), evidence_count=Count("evidence", distinct=True))
            .order_by("created_at")[:200]
        )
        return Response(ModerationQueueSerializer(reports, many=True).data)


class ModerationReportView(APIView):
    permission_classes = [IsModerator]

    def get(self, request, pk):
        report = get_object_or_404(Report.objects.select_related("identifier", "category", "reporter"), pk=pk)
        return Response(ModerationReportSerializer(report).data)


class ModerationActionView(APIView):
    permission_classes = [IsModerator]

    def post(self, request, pk):
        report = get_object_or_404(Report.objects.select_related("identifier", "category", "reporter"), pk=pk)
        serializer = ModerationActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action = serializer.validated_data["action"]
        reason = serializer.validated_data.get("reason", "")
        try:
            if action in DISPUTE_ACTIONS:
                dispute = report.disputes.filter(status="verified").first()
                if dispute is None:
                    raise WorkflowError("Нет подтверждённого оспаривания для решения.")
                decide_dispute(dispute, request.user, accept=action == ModerationAction.Action.DISPUTE_ACCEPT, reason=reason)
            else:
                apply_action(report, request.user, action, reason)
        except (WorkflowError, DisputeError) as error:
            raise ValidationError(str(error))

        report.refresh_from_db()
        return Response(ModerationReportSerializer(report).data)


class EvidenceFileView(APIView):
    permission_classes = [IsModerator]

    def get(self, request, pk):
        evidence = get_object_or_404(Evidence, pk=pk)
        path = evidence_path(evidence)
        if not path.exists():
            raise Http404
        record_event(
            "evidence.view",
            "evidence",
            evidence.pk,
            actor_id=request.user.pk,
            metadata={"report": str(evidence.report_id)},
        )
        response = FileResponse(path.open("rb"), content_type=evidence.mime_type)
        response["Content-Disposition"] = "inline"
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "no-store, private"
        return response
