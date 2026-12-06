from django.shortcuts import get_object_or_404, redirect, render
from apps.branches.models import Floor
from .models import Room, Bed
from .forms import RoomForm, BedForm

def room_add(request, floor_pk):
    floor = get_object_or_404(Floor.objects.select_related("branch"), pk=floor_pk)
    form = RoomForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        room = form.save(commit=False)
        room.floor = floor
        room.save()
        return redirect("rooms:room_detail", pk=room.pk)
    return render(request, "rooms/form.html", {"form":form, "title":f"Add room · {floor.name or floor.floor_number}", "back_url":f"/branches/floors/{floor.pk}/"})

def room_detail(request, pk):
    room = get_object_or_404(Room.objects.select_related("floor__branch"), pk=pk)
    beds = room.beds.all().order_by("bed_number")
    return render(request, "rooms/room_detail.html", {"room":room, "beds":beds})

def bed_add(request, room_pk):
    room = get_object_or_404(Room.objects.select_related("floor__branch"), pk=room_pk)
    form = BedForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        bed = form.save(commit=False)
        bed.room = room
        bed.save()
        return redirect("rooms:room_detail", pk=room.pk)
    return render(request, "rooms/form.html", {"form":form, "title":f"Add bed · Room {room.room_number}", "back_url":f"/rooms/{room.pk}/"})
