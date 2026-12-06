from django.contrib import messages
from django.db import transaction, models
from django.db.models import Exists, OuterRef, Sum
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
    from apps.payments.models import MonthlyBill
    from decimal import Decimal

    current_month = timezone.localdate().replace(day=1)
    member_ids = [allocation.member_id for allocation in occupied.values()]
    bills_by_member = {}
    for bill in MonthlyBill.objects.filter(
        member_id__in=member_ids, billing_month=current_month
    ).annotate(paid_total=Sum("payment_allocations__amount")):
        bill.paid_total = bill.paid_total or Decimal("0.00")
        bill.balance_total = max(bill.amount_due - bill.paid_total, Decimal("0.00"))
        bills_by_member[bill.member_id] = bill

    slot_rows = []
    for slot in slots:
        allocation = occupied.get(slot.pk)
        member = allocation.member if allocation else None
        slot_rows.append({
            "bed": slot,
            "member": member,
            "bill": bills_by_member.get(member.pk) if member else None,
        })

    occupied_count = len(occupied)
    return render(request, "rooms/room_detail.html", {
        "room": room,
        "beds": slots,
        "slot_rows": slot_rows,
        "current_month": current_month,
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
    from django.db.models import Prefetch
    from apps.payments.models import MonthlyBill
    from .models import RoomFeeHistory

    branch_id = request.GET.get("branch") or request.POST.get("branch") or ""
    fee_records = RoomFeeHistory.objects.filter(
        effective_from__lte=timezone.localdate()
    ).order_by("-effective_from", "-created_at")
    rooms = Room.objects.filter(
        is_active=True, floor__branch__is_active=True
    ).select_related("floor__branch").prefetch_related(
        Prefetch("fee_history", queryset=fee_records)
    ).order_by("floor__branch__name", "floor__floor_number", "room_number")
    if branch_id.isdigit():
        rooms = rooms.filter(floor__branch_id=int(branch_id))

    for room in rooms:
        latest_fee = next(iter(room.fee_history.all()), None)
        room.current_rent = latest_fee.monthly_fee if latest_fee else None

    if request.method == "POST":
        ids = request.POST.getlist("rooms")
        try:
            amount = Decimal(request.POST.get("monthly_fee", ""))
            effective = date.fromisoformat(request.POST.get("effective_from", ""))
            selected = list(rooms.filter(pk__in=ids))
            if amount <= 0 or not selected:
                raise ValueError("Select at least one room and enter a rent greater than zero.")
            if effective < date(2000, 1, 1):
                raise ValueError("Choose a valid effective date.")

            today = timezone.localdate()
            current_month = today.replace(day=1)
            billed_count = 0
            skipped_existing = 0
            total_billed = Decimal("0.00")

            with transaction.atomic():
                for room in selected:
                    RoomFeeHistory.objects.create(
                        room=room, monthly_fee=amount, effective_from=effective
                    )

                # Business rule confirmed by the owner: rent is charged per tenant,
                # not divided across occupants sharing a room.
                # Applying a rent effective today/past immediately creates this
                # month's full bill for each active tenant in each selected room.
                if effective <= today:
                    from .models import RoomAllocation
                    active_allocations = RoomAllocation.objects.filter(
                        bed__room__in=selected,
                        date_from__lte=today,
                    ).filter(
                        models.Q(date_to__isnull=True) | models.Q(date_to__gte=today)
                    ).select_related("member", "bed__room").order_by("member_id", "id")

                    seen_members = set()
                    for allocation in active_allocations:
                        if allocation.member_id in seen_members:
                            continue
                        seen_members.add(allocation.member_id)
                        bill, created = MonthlyBill.objects.get_or_create(
                            member=allocation.member,
                            billing_month=current_month,
                            defaults={
                                "room": allocation.bed.room,
                                "amount_due": amount,
                            },
                        )
                        if created:
                            billed_count += 1
                            total_billed += amount
                        else:
                            # Never overwrite an existing bill or any payment tied to it.
                            skipped_existing += 1

            summary = (
                f"Rent applied to {len(selected)} room(s). "
                f"{billed_count} tenant bill(s) generated for {current_month:%B %Y} "
                f"(₹{total_billed:,.2f})."
            )
            if effective > today:
                summary = f"Rent scheduled for {effective:%d %b %Y}; no bills generated yet."
            elif skipped_existing:
                summary += f" {skipped_existing} existing bill(s) were left unchanged."
            messages.success(request, summary)
            if effective <= today and billed_count == 0:
                messages.warning(
                    request,
                    "No new bills were generated. Check that selected rooms have active tenants "
                    "and that this month's bills do not already exist."
                )
            return redirect(f"/rooms/pricing/bulk/?branch={branch_id}" if branch_id else "rooms:bulk_rent")
        except (ValueError, InvalidOperation) as exc:
            messages.error(request, str(exc) or "Enter a valid rent and effective date.")

    return render(request, "rooms/bulk_rent.html", {
        "rooms": rooms,
        "today": timezone.localdate(),
        "branch_id": branch_id,
    })
