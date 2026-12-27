from django.contrib import admin

from .models import Identifier


@admin.register(Identifier)
class IdentifierAdmin(admin.ModelAdmin):
    list_display = ("type", "normalized_value", "masked_display", "created_at")
    list_filter = ("type",)
    search_fields = ("normalized_value",)
    readonly_fields = ("id", "created_at")
