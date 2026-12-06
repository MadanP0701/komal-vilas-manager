from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView
from django.shortcuts import redirect, render
from django.contrib import messages
from django.db import transaction, models
from decimal import Decimal
from django.db.models import Prefetch
from apps.payments.models import MonthlyBill
from apps.payments.services import ensure_month_bills
from .models import Member
from apps.rooms.models import RoomAllocation
from .services import create_member_allocation
from django.core.exceptions import ValidationError
from django.utils import timezone
from .forms import MemberForm, RoomAllocationForm


class MemberListView(ListView):
    model = Member
    template_name = "members/member_list.html"
    context_object_name = "members"
    ordering = ["full_name"]

    def get_queryset(self):
        ensure_month_bills(timezone.localdate().replace(day=1))
        queryset = Member.objects.order_by("full_name").prefetch_related(
            Prefetch("monthly_bills", queryset=MonthlyBill.objects.prefetch_related("payment_allocations"))
        )
        current_month = timezone.localdate().replace(day=1)
        for member in queryset:
            outstanding = Decimal("0.00")
            member.current_month_bill = None
            member.current_month_balance = Decimal("0.00")
            for bill in member.monthly_bills.all():
                paid = sum((allocation.amount for allocation in bill.payment_allocations.all()), Decimal("0.00"))
                balance = max(bill.amount_due - paid, Decimal("0.00"))
                outstanding += balance
                if bill.billing_month == current_month:
                    member.current_month_bill = bill
                    member.current_month_balance = balance
            member.total_outstanding = outstanding
        return queryset


class MemberCreateView(CreateView):
    model = Member
    form_class = MemberForm
    template_name = "members/form.html"
    success_url = reverse_lazy("members:member_list")
    extra_context = {"page_title": "Add member"}


class AllocationListView(ListView):
    model = RoomAllocation
    template_name = "members/allocation_list.html"
    context_object_name = "allocations"
    queryset = RoomAllocation.objects.select_related(
        "member", "bed__room__floor__branch"
    ).order_by("-date_from")


def allocation_add(request):
    form = RoomAllocationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                member, allocation = create_member_allocation(
                    full_name=form.cleaned_data.get("person_name", ""),
                    phone_number=form.cleaned_data.get("phone_number", ""),
                    bed=form.cleaned_data["bed"],
                    date_from=form.cleaned_data["date_from"],
                    existing_member=form.cleaned_data.get("existing_member"),
                )
            current_bill = MonthlyBill.objects.filter(
                member=member, billing_month=timezone.localdate().replace(day=1)
            ).first()
            messages.success(request, f"{member.full_name} assigned to Room {allocation.bed.room.room_number}.")
            if not current_bill:
                messages.warning(request, "No current-month bill was created. Check that this room has a rent effective today and that the joining date is not in the future.")
            return redirect("members:allocation_list")
        except ValidationError as exc:
            form.add_error(None, exc.messages[0])
    return render(request, "members/allocation_form.html", {"form": form})


def allocation_end(request, pk):
    from django.shortcuts import get_object_or_404
    from django.utils import timezone
    allocation = get_object_or_404(RoomAllocation, pk=pk, date_to__isnull=True)
    if request.method == "POST":
        end_date = timezone.localdate()
        if end_date < allocation.date_from:
            messages.error(request, "A future-dated allocation cannot be ended before its joining date.")
        else:
            allocation.date_to = end_date
            allocation.save(update_fields=["date_to"])
            still_allocated = allocation.member.room_allocations.filter(
                models.Q(date_to__isnull=True) | models.Q(date_to__gt=end_date)
            ).exists()
            if not still_allocated:
                allocation.member.is_active = False
                allocation.member.save(update_fields=["is_active", "updated_at"])
            messages.success(request, "Room allocation ended.")
    return redirect("members:allocation_list")
