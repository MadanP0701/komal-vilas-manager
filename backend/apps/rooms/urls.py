from django.urls import path
from . import views

app_name = "rooms"

urlpatterns = [
    path("", views.RoomListView.as_view(), name="room_list"),
    path("add/", views.RoomCreateView.as_view(), name="room_add"),
    path("beds/", views.BedListView.as_view(), name="bed_list"),
    path("beds/add/", views.BedCreateView.as_view(), name="bed_add"),
]
