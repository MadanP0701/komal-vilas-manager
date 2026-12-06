from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView
from .models import Room, Bed
from .forms import RoomForm, BedForm


class RoomListView(ListView):
    model = Room
    template_name = "rooms/room_list.html"
    context_object_name = "rooms"
    ordering = ["floor__branch__name", "floor__floor_number", "room_number"]


class RoomCreateView(CreateView):
    model = Room
    form_class = RoomForm
    template_name = "rooms/form.html"
    success_url = reverse_lazy("rooms:room_list")
    extra_context = {"page_title": "Add room"}


class BedListView(ListView):
    model = Bed
    template_name = "rooms/bed_list.html"
    context_object_name = "beds"
    ordering = ["room__floor__branch__name", "room__room_number", "bed_number"]


class BedCreateView(CreateView):
    model = Bed
    form_class = BedForm
    template_name = "rooms/form.html"
    success_url = reverse_lazy("rooms:bed_list")
    extra_context = {"page_title": "Add bed"}
