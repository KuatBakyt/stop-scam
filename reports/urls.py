from django.urls import path

from . import views

urlpatterns = [
    path("new/", views.new_report, name="report-new"),
    path("mine/", views.my_reports, name="my-reports"),
]
