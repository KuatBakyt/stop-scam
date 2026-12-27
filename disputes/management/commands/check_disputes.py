from django.core.management.base import BaseCommand

from disputes.models import Dispute, DisputeStatus
from disputes.services import check_ownership


class Command(BaseCommand):
    help = "Проверяет DNS-записи для оспариваний в статусе ожидания. Запускать по расписанию (например, раз в час)."

    def handle(self, *args, **options):
        pending = list(Dispute.objects.select_related("report__identifier").filter(status=DisputeStatus.VERIFYING))
        confirmed = sum(1 for dispute in pending if check_ownership(dispute))
        self.stdout.write(f"Проверено: {len(pending)}, подтверждено: {confirmed}")
