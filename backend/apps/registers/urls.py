from django.urls import path
from . import views

app_name = "registers"
urlpatterns = [
    path("", views.register_home, name="home"),
    path("export.xlsx", views.export_workbook, name="export"),
]
