from django.urls import path
from . import views

app_name = "members"

urlpatterns = [
    path("", views.MemberListView.as_view(), name="member_list"),
    path("add/", views.MemberCreateView.as_view(), name="member_add"),
    path("allocations/", views.AllocationListView.as_view(), name="allocation_list"),
    path("allocations/add/", views.allocation_add, name="allocation_add"),
    path("allocations/<int:pk>/end/", views.allocation_end, name="allocation_end"),
]
