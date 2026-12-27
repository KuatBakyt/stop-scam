from django.contrib import messages
from django.shortcuts import redirect, render

from accounts.decorators import verified_required
from search.normalization import InvalidDomain

from .forms import ReportForm
from .models import Report
from .services import DAILY_LIMIT, create_domain_report, reports_sent_last_day


@verified_required
def new_report(request):
    if request.method == "POST":
        form = ReportForm(request.POST)
        if form.is_valid():
            if reports_sent_last_day(request.user) >= DAILY_LIMIT:
                form.add_error(None, f"За сутки можно отправить не больше {DAILY_LIMIT} сообщений. Попробуйте позже.")
            else:
                create_domain_report(
                    request.user,
                    domain=form.cleaned_data["identifier"],
                    category=form.cleaned_data["category"],
                    description=form.cleaned_data["description"],
                    event_date=form.cleaned_data["event_date"],
                    loss_amount=form.cleaned_data["loss_amount"],
                )
                messages.success(request, "Сообщение принято и будет проверено модератором. До публикации оно не видно другим пользователям.")
                return redirect("my-reports")
    else:
        form = ReportForm()

    return render(request, "reports/new.html", {"form": form})


@verified_required
def my_reports(request):
    reports = Report.objects.filter(reporter=request.user).select_related("identifier", "category")[:100]
    return render(request, "reports/mine.html", {"reports": reports})
