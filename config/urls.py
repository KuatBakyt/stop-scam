from django.contrib import admin
from django.urls import include, path

from catalog.views import CategoryListView
from config.views import HealthView
from search.views import SearchView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("reports/", include("reports.urls")),
    path("moderation/", include("moderation.urls")),
    path("", include("disputes.urls")),
    path("api/v1/health", HealthView.as_view(), name="health"),
    path("api/v1/categories", CategoryListView.as_view(), name="categories"),
    path("api/v1/search", SearchView.as_view(), name="search"),
    path("", include("web.urls")),
]
