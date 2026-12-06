from django.contrib import messages
from django.db import transaction, models
from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.branches.models import Floor
from apps.members.models import Member
from .models import Room, Bed, RoomAllocation
from .forms import RoomForm, RoomPersonForm
from apps.members.services import create_member_allocation
from django.core.exceptions import ValidationError


def room_add(request, floor_pk):
    floor = get_object_or_404(Floor.objects.select_related("branch"), pk=floor_pk)
    form = RoomForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        room = form.save(commit=False)
        room.floor = floor
        if Room.objects.filter(floor=floor, room_number=room.room_number).exists():
            form.add_error('room_number', 'This room number already exists on this floor.')
            return render(request, "rooms/form.html", {"form": form, "title": f"Add room · {floor.name or floor.floor_number}", "back_url": f"/branches/floors/{floor.pk}/"})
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
    from datetime import date
    from decimal import Decimal
    from django.db.models import Sum
    from apps.payments.models import MonthlyBill
    from apps.payments.services import ensure_month_bills

    room = get_object_or_404(Room.objects.select_related("floor__branch"), pk=pk)
    existing = room.beds.count()
    for slot_number in range(existing + 1, room.capacity + 1):
        Bed.objects.get_or_create(room=room, bed_number=str(slot_number))
    today = timezone.localdate()
    month_start = today.replace(day=1)
    ensure_month_bills(month_start)
    slots = room.beds.filter(is_active=True).order_by("id")
    occupied = {
        allocation.bed_id: allocation
        for allocation in RoomAllocation.objects.filter(
            bed__room=room, date_from__lte=today
        ).filter(models.Q(date_to__isnull=True) | models.Q(date_to__gte=today)).select_related("member")
    }
    slot_rows = []
    for slot in slots:
        allocation = occupied.get(slot.pk)
        row = {"bed": slot, "member": allocation.member if allocation else None}
        if allocation:
            bill = MonthlyBill.objects.filter(member=allocation.member, billing_month=month_start).annotate(
                paid_total=Sum("payment_allocations__amount")
            ).first()
            row["bill"] = bill
            row["paid"] = (bill.paid_total or Decimal("0.00")) if bill else Decimal("0.00")
            row["balance"] = max(bill.amount_due - row["paid"], Decimal("0.00")) if bill else None
        slot_rows.append(row)
    occupied_count = len(occupied)
    fee = room.fee_history.filter(effective_from__lte=today).order_by("-effective_from", "-created_at").first()
    return render(request, "rooms/room_detail.html", {
        "room": room, "beds": slots, "slot_rows": slot_rows,
        "occupied_count": occupied_count,
        "available_count": max(room.capacity - occupied_count, 0),
        "current_rent": fee.monthly_fee if fee else None,
        "month_start": month_start,
    })


def room_person_add(request, pk):
    room = get_object_or_404(Room.objects.select_related("floor__branch"), pk=pk, is_active=True, floor__branch__is_active=True)
    form = RoomPersonForm(request.POST or None, initial={"date_of_joining": timezone.localdate()})

    if request.method == "POST" and form.is_valid():
        joining = form.cleaned_data["date_of_joining"]
        with transaction.atomic():
            for slot_number in range(1, room.capacity + 1):
                Bed.objects.get_or_create(room=room, bed_number=str(slot_number))
            active_allocation = RoomAllocation.objects.filter(
                bed_id=OuterRef("pk"), date_from__lte=joining
            ).filter(models.Q(date_to__isnull=True) | models.Q(date_to__gte=joining))
            available_bed = room.beds.filter(is_active=True).annotate(
                has_active_allocation=Exists(active_allocation)
            ).filter(has_active_allocation=False).order_by("id").first()
            if available_bed is None:
                form.add_error(None, "This room is full for the selected joining date.")
            else:
                try:
                    member, allocation = create_member_allocation(
                        full_name=form.cleaned_data.get("full_name", ""),
                        phone_number=form.cleaned_data.get("phone_number", ""),
                        bed=available_bed, date_from=joining,
                        existing_member=form.cleaned_data.get("existing_member"),
                    )
                    from apps.payments.models import MonthlyBill
                    current_bill = MonthlyBill.objects.filter(
                        member=member, billing_month=timezone.localdate().replace(day=1)
                    ).first()
                    messages.success(request, f"{member.full_name} added to Room {room.room_number}.")
                    if not current_bill:
                        messages.warning(request, "No current-month bill was created. Check that this room has a rent effective today and that the joining date is not in the future.")
                    return redirect("rooms:room_detail", pk=room.pk)
                except ValidationError as exc:
                    form.add_error(None, exc.messages[0])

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
            if not amount.is_finite() or amount <= 0 or not selected:
                raise ValueError("Select at least one room and enter a valid rent greater than zero.")
            if effective < date(2000, 1, 1):
                raise ValueError("Choose a valid effective date.")

            today = timezone.localdate()
            current_month = today.replace(day=1)
            billed_count = 0
            skipped_existing = 0
            total_billed = Decimal("0.00")

            with transaction.atomic():
                for room in selected:
                    RoomFeeHistory.objects.update_or_create(
                        room=room, effective_from=effective,
                        defaults={"monthly_fee": amount},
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
                    ).select_related("member", "bed__room").order_by("member_id", "-date_from", "-id")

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
