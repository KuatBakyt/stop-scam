from django.urls import path

from . import views

urlpatterns = [
    path("", views.queue, name="moderation-queue"),
    path("reports/<uuid:pk>/", views.report_detail, name="moderation-report"),
    path("evidence/<uuid:pk>/", views.evidence_file, name="moderation-evidence"),
]
