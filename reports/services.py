from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from audit.models import record_event
from search.models import Identifier, IdentifierType

from .models import Report, ReportStatus

DAILY_LIMIT = 5


def reports_sent_last_day(user):
    return Report.objects.filter(
        reporter=user,
        created_at__gte=timezone.now() - timedelta(days=1),
    ).count()


def create_domain_report(user, *, domain, category, description, event_date=None, loss_amount=None):
    with transaction.atomic():
        identifier, _ = Identifier.objects.get_or_create(
            type=IdentifierType.DOMAIN,
            normalized_value=domain,
        )
        report = Report.objects.create(
            identifier=identifier,
            category=category,
            reporter=user,
            description=description,
            event_date=event_date,
            loss_amount_kzt=loss_amount,
            status=ReportStatus.PENDING,
        )
        record_event("report.create", "report", report.pk, actor_id=user.pk)
    return report
