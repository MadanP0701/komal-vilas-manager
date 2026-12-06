from django.urls import path

from . import views

app_name = "analytics"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("reports/", views.dashboard, name="dashboard"),
    path("settings/", views.settings_page, name="settings"),
]
