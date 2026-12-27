from django.core.management.base import BaseCommand
from django.utils import timezone

from reports.models import Evidence
from reports.uploads import evidence_path


class Command(BaseCommand):
    help = "Удаляет материалы, срок хранения которых истёк. Запускать по расписанию."

    def handle(self, *args, **options):
        expired = Evidence.objects.filter(delete_after__lt=timezone.now())
        removed = 0
        for evidence in expired.iterator():
            path = evidence_path(evidence)
            if path.exists():
                path.unlink()
            evidence.delete()
            removed += 1
        self.stdout.write(f"Удалено материалов: {removed}")
