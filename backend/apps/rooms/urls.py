from django.urls import path
from . import views

app_name = "rooms"
urlpatterns = [
    path("pricing/bulk/", views.bulk_rent, name="bulk_rent"),
    path("floors/<int:floor_pk>/add/", views.room_add, name="room_add"),
    path("<int:pk>/", views.room_detail, name="room_detail"),
    path("<int:pk>/add-person/", views.room_person_add, name="room_person_add"),
    path("<int:room_pk>/beds/add/", views.bed_add, name="bed_add"),
]
