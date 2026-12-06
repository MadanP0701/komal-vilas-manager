from django.urls import path
from . import views

app_name = "branches"
urlpatterns = [
    path("", views.BranchListView.as_view(), name="branch_list"),
    path("add/", views.BranchCreateView.as_view(), name="branch_add"),
    path("floors/", views.FloorListView.as_view(), name="floor_list"),
    path("floors/add/", views.FloorCreateView.as_view(), name="floor_add"),
]
