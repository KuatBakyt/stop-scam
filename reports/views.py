from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import verified_required
from disputes.models import ACTIVE_STATUSES, Dispute

from .flags import FlagForm, flag_allowed, ip_hash
from .forms import ReportForm
from .models import PUBLIC_STATUSES, Flag, Report
from .services import DAILY_LIMIT, create_domain_report, reports_sent_last_day
from .uploads import store_evidence, validate_uploads


@verified_required
def new_report(request):
    if request.method == "POST":
        form = ReportForm(request.POST)
        uploads = request.FILES.getlist("evidence")
        files, file_errors = validate_uploads(uploads)
        for error in file_errors:
            form.add_error(None, error)
        if form.is_valid() and not file_errors:
            if reports_sent_last_day(request.user) >= DAILY_LIMIT:
                form.add_error(None, f"За сутки можно отправить не больше {DAILY_LIMIT} сообщений. Попробуйте позже.")
            else:
                with transaction.atomic():
                    report = create_domain_report(
                        request.user,
                        domain=form.cleaned_data["identifier"],
                        category=form.cleaned_data["category"],
                        description=form.cleaned_data["description"],
                        event_date=form.cleaned_data["event_date"],
                        loss_amount=form.cleaned_data["loss_amount"],
                    )
                    store_evidence(report, files)
                messages.success(request, "Сообщение принято и будет проверено модератором. До публикации оно не видно другим пользователям.")
                return redirect("my-reports")
    else:
        form = ReportForm()

    return render(request, "reports/new.html", {"form": form})


@verified_required
def my_reports(request):
    reports = Report.objects.filter(reporter=request.user).select_related("identifier", "category")[:100]
    return render(request, "reports/mine.html", {"reports": reports})


def report_detail(request, slug):
    report = get_object_or_404(
        Report.objects.select_related("identifier", "category"),
        slug=slug,
        status__in=PUBLIC_STATUSES,
    )
    dispute = None
    can_dispute = False
    if request.user.is_authenticated and request.user.is_email_verified and report.identifier.type == "domain":
        dispute = Dispute.objects.filter(report=report, requester=request.user).first()
        can_dispute = not Dispute.objects.filter(report=report, status__in=ACTIVE_STATUSES).exists()

    context = {
        "report": report,
        "has_evidence": report.evidence.exists(),
        "flag_form": FlagForm(),
        "can_dispute": can_dispute,
        "dispute": dispute,
    }
    return render(request, "reports/detail.html", context)


@require_POST
def flag_report(request, slug):
    report = get_object_or_404(Report, slug=slug, status__in=PUBLIC_STATUSES)
    form = FlagForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Выберите причину жалобы.")
        return redirect("report-detail", slug=report.slug)

    if form.cleaned_data["website"]:
        messages.success(request, "Жалоба принята. Публикация не изменяется автоматически.")
        return redirect("report-detail", slug=report.slug)

    hashed = ip_hash(request.META.get("REMOTE_ADDR"))
    if not flag_allowed(hashed):
        messages.error(request, "Слишком много жалоб с вашего адреса. Попробуйте позже.")
        return redirect("report-detail", slug=report.slug)

    Flag.objects.create(
        report=report,
        reporter=request.user if request.user.is_authenticated else None,
        reason=form.cleaned_data["reason"],
        comment=form.cleaned_data["comment"],
        ip_hash=hashed,
    )
    messages.success(request, "Жалоба принята. Публикация не изменяется автоматически.")
    return redirect("report-detail", slug=report.slug)
