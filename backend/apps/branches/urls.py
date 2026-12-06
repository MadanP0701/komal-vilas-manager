from django.urls import path
from . import views
app_name = "branches"
urlpatterns = [
    path("", views.branch_list, name="branch_list"),
    path("add/", views.branch_add, name="branch_add"),
    path("<int:pk>/", views.branch_detail, name="branch_detail"),
    path("<int:branch_pk>/floors/add/", views.floor_add, name="floor_add"),
    path("floors/<int:pk>/", views.floor_detail, name="floor_detail"),
]
