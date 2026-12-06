from django.contrib import messages
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.branches.models import Floor
from apps.members.models import Member
from .models import Room, Bed, RoomAllocation
from .forms import RoomForm, RoomPersonForm


def room_add(request, floor_pk):
    floor = get_object_or_404(Floor.objects.select_related("branch"), pk=floor_pk)
    form = RoomForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        room = form.save(commit=False)
        room.floor = floor
        room.save()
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
    existing = room.beds.count()
    for slot_number in range(existing + 1, room.capacity + 1):
        Bed.objects.get_or_create(room=room, bed_number=str(slot_number))
    slots = room.beds.filter(is_active=True).order_by("id")
    occupied = {
        allocation.bed_id: allocation
        for allocation in RoomAllocation.objects.filter(
            bed__room=room, date_to__isnull=True
        ).select_related("member")
    }
    slot_rows = [
        {"bed": slot, "member": occupied.get(slot.pk).member if slot.pk in occupied else None}
        for slot in slots
    ]
    occupied_count = len(occupied)
    return render(request, "rooms/room_detail.html", {
        "room": room,
        "beds": slots,
        "slot_rows": slot_rows,
        "occupied_count": occupied_count,
        "available_count": max(room.capacity - occupied_count, 0),
    })


def room_person_add(request, pk):
    room = get_object_or_404(Room.objects.select_related("floor__branch"), pk=pk, is_active=True)
    form = RoomPersonForm(request.POST or None, initial={"date_of_joining": timezone.localdate()})

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            # Make sure the room has one internal allocation slot per capacity place.
            for slot_number in range(1, room.capacity + 1):
                Bed.objects.get_or_create(room=room, bed_number=str(slot_number))

            # A place is available when it has NO active allocation.
            # Using exclude(allocations__date_to__isnull=True) on a reverse
            # relation can incorrectly filter out beds with no allocations.
            active_allocation = RoomAllocation.objects.filter(
                bed_id=OuterRef("pk"),
                date_to__isnull=True,
            )
            available_bed = (
                room.beds.filter(is_active=True)
                .annotate(has_active_allocation=Exists(active_allocation))
                .filter(has_active_allocation=False)
                .order_by("id")
                .first()
            )
            if available_bed is None:
                form.add_error(None, "This room is full. There are no available places.")
            else:
                phone = form.cleaned_data["phone_number"].strip()
                member = Member.objects.filter(phone_number=phone).first()
                if member and member.room_allocations.filter(date_to__isnull=True).exists():
                    form.add_error("phone_number", "This person already has an active room allocation.")
                else:
                    if member is None:
                        member = Member.objects.create(
                            full_name=form.cleaned_data["full_name"].strip(),
                            phone_number=phone,
                            date_of_joining=form.cleaned_data["date_of_joining"],
                            is_active=True,
                        )
                    else:
                        member.full_name = form.cleaned_data["full_name"].strip()
                        member.date_of_joining = form.cleaned_data["date_of_joining"]
                        member.is_active = True
                        member.save(update_fields=["full_name", "date_of_joining", "is_active", "updated_at"])
                    RoomAllocation.objects.create(
                        member=member,
                        bed=available_bed,
                        date_from=form.cleaned_data["date_of_joining"],
                    )
                    messages.success(request, f"{member.full_name} added to Room {room.room_number}.")
                    return redirect("rooms:room_detail", pk=room.pk)

    return render(request, "rooms/add_person.html", {"room": room, "form": form})


def bed_add(request, room_pk):
    room = get_object_or_404(Room, pk=room_pk)
    return redirect("rooms:room_detail", pk=room.pk)


def bulk_rent(request):
    from datetime import date
    from decimal import Decimal, InvalidOperation
    from django.contrib import messages
    from django.db import transaction
    from django.shortcuts import redirect
    from .models import RoomFeeHistory
    from django.db.models import Prefetch
    branch_id = request.GET.get("branch") or request.POST.get("branch") or ""
    fee_records = RoomFeeHistory.objects.filter(effective_from__lte=timezone.localdate()).order_by("-effective_from", "-created_at")
    rooms = Room.objects.filter(is_active=True, floor__branch__is_active=True).select_related("floor__branch").prefetch_related(Prefetch("fee_history", queryset=fee_records)).order_by("floor__branch__name", "floor__floor_number", "room_number")
    if branch_id.isdigit():
        rooms = rooms.filter(floor__branch_id=int(branch_id))
    for room in rooms:
        room.current_rent = next(iter(room.fee_history.all()), None)
        room.current_rent = room.current_rent.monthly_fee if room.current_rent else None
    if request.method == "POST":
        ids = request.POST.getlist("rooms")
        try:
            amount = Decimal(request.POST.get("monthly_fee", ""))
            effective = date.fromisoformat(request.POST.get("effective_from", ""))
            selected = list(rooms.filter(pk__in=ids))
            if amount <= 0 or not selected:
                raise ValueError("Select at least one room and enter a rent greater than zero.")
            with transaction.atomic():
                for room in selected:
                    RoomFeeHistory.objects.create(room=room, monthly_fee=amount, effective_from=effective)
            messages.success(request, f"₹{amount:,.2f} monthly rent applied to {len(selected)} room(s) from {effective:%d %b %Y}.")
            return redirect(f"/rooms/pricing/bulk/?branch={branch_id}" if branch_id else "rooms:bulk_rent")
        except (ValueError, InvalidOperation) as exc:
            messages.error(request, str(exc) or "Enter a valid rent and effective date.")
    return render(request, "rooms/bulk_rent.html", {"rooms": rooms, "today": timezone.localdate(), "branch_id": branch_id})
