from django.shortcuts import get_object_or_404, redirect, render
from apps.branches.models import Floor
from apps.members.models import Member
from apps.members.forms import RoomAllocationForm
from .models import Room, Bed
from .forms import RoomForm


def room_add(request, floor_pk):
    floor = get_object_or_404(Floor.objects.select_related("branch"), pk=floor_pk)
    form = RoomForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        room = form.save(commit=False)
        room.floor = floor
        room.save()
        # Capacity defines the number of occupant places. Internal slot labels
        # are retained only to preserve the existing allocation relationships.
        for slot_number in range(1, room.capacity + 1):
            Bed.objects.create(room=room, bed_number=str(slot_number))
        return redirect("rooms:room_detail", pk=room.pk)
    return render(request, "rooms/form.html", {
        "form": form,
        "title": f"Add room · {floor.name or floor.floor_number}",
        "back_url": f"/branches/floors/{floor.pk}/",
    })


def room_detail(request, pk):
    room = get_object_or_404(Room.objects.select_related("floor__branch"), pk=pk)
    # Keep slot count aligned with room capacity, including rooms created before
    # automatic slot generation was introduced.
    existing = room.beds.count()
    for slot_number in range(existing + 1, room.capacity + 1):
        Bed.objects.get_or_create(room=room, bed_number=str(slot_number))
    slots = room.beds.filter(is_active=True).order_by("id")
    occupied = {
        allocation.bed_id: allocation
        for allocation in (
            __import__("apps.rooms.models", fromlist=["RoomAllocation"])
            .RoomAllocation.objects.filter(
                bed__room=room, date_to__isnull=True
            ).select_related("member")
        )
    }
    slot_rows = [{"bed": slot, "member": occupied.get(slot.pk).member if slot.pk in occupied else None}
                 for slot in slots]
    available_members = Member.objects.filter(is_active=True).order_by("full_name")
    return render(request, "rooms/room_detail.html", {
        "room": room,
        "beds": slots,
        "slot_rows": slot_rows,
        "occupied_count": len(occupied),
        "available_members": available_members,
    })


def bed_add(request, room_pk):
    # Capacity is now managed by the room itself. This legacy endpoint redirects
    # to the room rather than inviting users to number beds manually.
    room = get_object_or_404(Room, pk=room_pk)
    return redirect("rooms:room_detail", pk=room.pk)
