from django.contrib import messages
from django.db.models import Count
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import moderator_required
from audit.models import record_event
from disputes.models import DisputeStatus
from disputes.services import DisputeError, decide_dispute
from reports.models import Evidence, Report, ReportStatus
from reports.uploads import evidence_path
from reports.workflow import DISPUTE_ACTIONS, WorkflowError, apply_action

from .forms import ModerationForm

QUEUE_STATUSES = [ReportStatus.PENDING, ReportStatus.IN_REVIEW, ReportStatus.DISPUTED]


@moderator_required
def queue(request):
    reports = (
        Report.objects.filter(status__in=QUEUE_STATUSES)
        .select_related("identifier", "category")
        .annotate(flags_count=Count("flags", distinct=True), evidence_count=Count("evidence", distinct=True))
        .order_by("created_at")[:200]
    )
    return render(request, "moderation/queue.html", {"reports": reports})


@moderator_required
def report_detail(request, pk):
    report = get_object_or_404(Report.objects.select_related("identifier", "category", "reporter"), pk=pk)
    dispute = report.disputes.filter(status=DisputeStatus.VERIFIED).first()

    if request.method == "POST":
        form = ModerationForm(request.POST)
        if form.is_valid():
            action = form.cleaned_data["action"]
            reason = form.cleaned_data["reason"]
            try:
                if action in DISPUTE_ACTIONS:
                    if dispute is None:
                        raise WorkflowError("Нет подтверждённого оспаривания для решения.")
                    decide_dispute(dispute, request.user, accept=action == "dispute_accept", reason=reason)
                else:
                    apply_action(report, request.user, action, reason)
            except (WorkflowError, DisputeError) as error:
                form.add_error(None, str(error))
            else:
                messages.success(request, "Решение сохранено.")
                return redirect("moderation-report", pk=report.pk)
    else:
        form = ModerationForm()

    context = {
        "report": report,
        "evidence": report.evidence.all(),
        "flags": report.flags.all()[:50],
        "history": report.moderation_actions.select_related("moderator")[:50],
        "dispute": dispute,
        "form": form,
    }
    return render(request, "moderation/report.html", context)


@moderator_required
def evidence_file(request, pk):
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
