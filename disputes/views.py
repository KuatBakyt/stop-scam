from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import verified_required
from reports.models import PUBLIC_STATUSES, Report

from .forms import DisputeForm
from .models import Dispute
from .services import DisputeError, check_ownership, start_dispute


@verified_required
@require_POST
def start(request, slug):
    report = get_object_or_404(Report.objects.select_related("identifier"), slug=slug, status__in=PUBLIC_STATUSES)
    form = DisputeForm(request.POST)
    if form.is_valid():
        try:
            dispute = start_dispute(request.user, report, form.cleaned_data["statement"])
        except DisputeError as error:
            messages.error(request, str(error))
        else:
            return redirect("dispute-detail", pk=dispute.pk)
    else:
        messages.error(request, "Проверьте текст оспаривания: от 20 до 2000 символов.")
    return redirect("report-detail", slug=report.slug)


@verified_required
def detail(request, pk):
    dispute = get_object_or_404(Dispute.objects.select_related("report__identifier"), pk=pk)
    if dispute.requester_id != request.user.pk:
        raise Http404
    return render(request, "disputes/detail.html", {"dispute": dispute})


@verified_required
@require_POST
def check(request, pk):
    dispute = get_object_or_404(Dispute.objects.select_related("report__identifier"), pk=pk)
    if dispute.requester_id != request.user.pk:
        raise Http404
    if check_ownership(dispute):
        messages.success(request, "Владение подтверждено. Модератор рассмотрит оспаривание.")
    else:
        messages.error(request, "DNS-запись пока не найдена. Проверка может занять время; повторите позже.")
    return redirect("dispute-detail", pk=dispute.pk)
