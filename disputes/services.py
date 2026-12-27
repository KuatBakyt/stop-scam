import secrets
from datetime import timedelta

import dns.exception
import dns.resolver
from django.db import transaction
from django.utils import timezone

from reports.models import PUBLIC_STATUSES
from reports.workflow import apply_action, mark_disputed
from search.models import IdentifierType

from .models import ACTIVE_STATUSES, Dispute, DisputeStatus

DISPUTE_TTL = timedelta(days=7)


class DisputeError(Exception):
    pass


def resolve_txt(name):
    try:
        answers = dns.resolver.resolve(name, "TXT", lifetime=5)
    except dns.exception.DNSException:
        return []
    return [b"".join(rdata.strings).decode("utf-8", "replace") for rdata in answers]


def start_dispute(user, report, statement):
    if report.identifier.type != IdentifierType.DOMAIN:
        raise DisputeError("Оспаривание пока доступно только для сайтов.")
    if report.status not in PUBLIC_STATUSES:
        raise DisputeError("Оспорить можно только опубликованное сообщение.")
    if Dispute.objects.filter(report=report, status__in=ACTIVE_STATUSES).exists():
        raise DisputeError("По этому сообщению уже есть активное оспаривание.")
    return Dispute.objects.create(
        report=report,
        requester=user,
        statement=statement,
        token=secrets.token_hex(16),
        expires_at=timezone.now() + DISPUTE_TTL,
    )


def check_ownership(dispute, resolver=None):
    resolver = resolver or resolve_txt
    if dispute.status == DisputeStatus.VERIFIED:
        return True
    if dispute.status != DisputeStatus.VERIFYING:
        return False
    if timezone.now() > dispute.expires_at:
        dispute.status = DisputeStatus.EXPIRED
        dispute.save(update_fields=["status"])
        return False
    if dispute.record_value not in resolver(dispute.record_name):
        return False

    with transaction.atomic():
        dispute.status = DisputeStatus.VERIFIED
        dispute.verified_at = timezone.now()
        dispute.save(update_fields=["status", "verified_at"])
        mark_disputed(dispute.report)
    return True


def decide_dispute(dispute, moderator, accept, reason):
    if dispute.status != DisputeStatus.VERIFIED:
        raise DisputeError("Решение возможно только после подтверждения владения.")
    action = "dispute_accept" if accept else "dispute_reject"
    with transaction.atomic():
        apply_action(dispute.report, moderator, action, reason)
        dispute.status = DisputeStatus.ACCEPTED if accept else DisputeStatus.REJECTED
        dispute.decided_at = timezone.now()
        dispute.save(update_fields=["status", "decided_at"])
    return dispute
