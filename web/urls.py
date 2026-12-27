from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("search/", views.search_page, name="search-page"),
    path("rules/", views.legal, {"page": "rules"}, name="rules"),
    path("privacy/", views.legal, {"page": "privacy"}, name="privacy"),
    path("terms/", views.legal, {"page": "terms"}, name="terms"),
]
