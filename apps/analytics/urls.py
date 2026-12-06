from django.urls import path

from . import views

app_name = "analytics"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("reports/", views.dashboard, name="dashboard"),
    path("registers/", views.registers, name="registers"),
    path("registers/export/", views.registers_export, name="registers_export"),
]
