from django.urls import path

from . import views

urlpatterns = [
    path("new/", views.new_report, name="report-new"),
    path("mine/", views.my_reports, name="my-reports"),
    path("<slug:slug>/", views.report_detail, name="report-detail"),
    path("<slug:slug>/flag/", views.flag_report, name="report-flag"),
]
