from django.urls import path

from . import views

urlpatterns = [
    path("reports/<slug:slug>/dispute/", views.start, name="dispute-start"),
    path("disputes/<uuid:pk>/", views.detail, name="dispute-detail"),
    path("disputes/<uuid:pk>/check/", views.check, name="dispute-check"),
]
