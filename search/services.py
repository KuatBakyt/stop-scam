from django.db.models import Count, Max

from reports.models import PUBLIC_STATUSES, Report

NOT_FOUND_DISCLAIMER = "Опубликованных сообщений не найдено. Это не означает, что сайт безопасен."
FOUND_DISCLAIMER = "Сообщения пользователей не являются установленным фактом. Отсутствие сообщений не гарантирует безопасность сайта."


def search_domain(domain):
    reports = Report.objects.filter(
        identifier__type="domain",
        identifier__normalized_value=domain,
        status__in=PUBLIC_STATUSES,
    )
    totals = reports.aggregate(published_count=Count("id"), last_published_at=Max("published_at"))
    if not totals["published_count"]:
        return {"status": "not_found", "disclaimer": NOT_FOUND_DISCLAIMER}

    categories = (
        reports.values("category__code", "category__name_ru")
        .annotate(count=Count("id"))
        .order_by("-count", "category__code")
    )
    return {
        "status": "found",
        "published_count": totals["published_count"],
        "last_published_at": totals["last_published_at"],
        "categories": [
            {"code": row["category__code"], "name": row["category__name_ru"], "count": row["count"]}
            for row in categories
        ],
        "disclaimer": FOUND_DISCLAIMER,
    }
