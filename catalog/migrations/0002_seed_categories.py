from django.db import migrations

CATEGORIES = [
    ("prepayment", "Предоплата", 10),
    ("phishing", "Фишинг", 20),
    ("fake_shop", "Поддельный магазин", 30),
    ("rental", "Аренда", 40),
    ("job", "Работа и вакансии", 50),
    ("investment", "Инвестиционное предложение", 60),
    ("call_or_message", "Звонок или сообщение", 70),
    ("other", "Другое", 80),
]


def seed_categories(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    for code, name_ru, sort_order in CATEGORIES:
        Category.objects.update_or_create(
            code=code,
            defaults={"name_ru": name_ru, "sort_order": sort_order, "is_active": True},
        )


def unseed_categories(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    Category.objects.filter(code__in=[code for code, _, _ in CATEGORIES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_categories, unseed_categories),
    ]
