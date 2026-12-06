from django.urls import path
from . import views

app_name = "members"

urlpatterns = [
    path("", views.MemberListView.as_view(), name="member_list"),
    path("add/", views.MemberCreateView.as_view(), name="member_add"),
]
