from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("expenses/", views.expense_report, name="expenses"),
    path("monthly/", views.monthly_report, name="monthly"),
    path("categories/", views.category_report, name="categories"),
    path(
        "download/<str:report_type>/<str:file_format>/",
        views.download_report,
        name="download",
    ),
]
