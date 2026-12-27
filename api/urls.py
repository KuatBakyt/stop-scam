from django.urls import path

from catalog.views import CategoryListView
from config.views import HealthView
from search.views import SearchView

from . import views

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("categories/", CategoryListView.as_view(), name="categories"),
    path("search/", SearchView.as_view(), name="search"),
    path("auth/csrf/", views.CsrfView.as_view(), name="auth-csrf"),
    path("auth/me/", views.MeView.as_view(), name="auth-me"),
    path("auth/register/", views.RegisterView.as_view(), name="auth-register"),
    path("auth/verify-email/", views.VerifyEmailView.as_view(), name="auth-verify-email"),
    path("auth/login/", views.LoginView.as_view(), name="auth-login"),
    path("auth/logout/", views.LogoutView.as_view(), name="auth-logout"),
    path("auth/password-reset/", views.PasswordResetRequestView.as_view(), name="auth-password-reset"),
    path(
        "auth/password-reset/confirm/",
        views.PasswordResetConfirmView.as_view(),
        name="auth-password-reset-confirm",
    ),
    path("reports/", views.ReportCreateView.as_view(), name="report-create"),
    path("reports/<slug:slug>/", views.PublicReportView.as_view(), name="report-detail"),
    path("reports/<slug:slug>/flags/", views.ReportFlagView.as_view(), name="report-flag"),
    path("reports/<slug:slug>/disputes/", views.DisputeStartView.as_view(), name="dispute-start"),
    path("me/reports/", views.MyReportsView.as_view(), name="my-reports"),
    path("disputes/<uuid:pk>/", views.DisputeDetailView.as_view(), name="dispute-detail"),
    path("disputes/<uuid:pk>/check/", views.DisputeCheckView.as_view(), name="dispute-check"),
    path("moderation/reports/", views.ModerationQueueView.as_view(), name="moderation-queue"),
    path("moderation/reports/<uuid:pk>/", views.ModerationReportView.as_view(), name="moderation-report"),
    path(
        "moderation/reports/<uuid:pk>/actions/",
        views.ModerationActionView.as_view(),
        name="moderation-action",
    ),
    path("moderation/evidence/<uuid:pk>/", views.EvidenceFileView.as_view(), name="moderation-evidence"),
]
