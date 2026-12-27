from django.contrib import admin

from .models import Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("identifier", "category", "status", "created_at", "published_at")
    list_filter = ("status", "category")
    search_fields = ("identifier__normalized_value", "slug")
    readonly_fields = ("id", "slug", "reporter", "created_at", "updated_at")
    exclude = ("moderated_by",)
