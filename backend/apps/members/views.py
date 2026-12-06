from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView
from django.shortcuts import redirect, render
from django.contrib import messages
from django.db import transaction
from decimal import Decimal
from django.db.models import Prefetch
from apps.payments.models import MonthlyBill
from .models import Member
from apps.rooms.models import RoomAllocation
from .forms import MemberForm, RoomAllocationForm


class MemberListView(ListView):
    model = Member
    template_name = "members/member_list.html"
    context_object_name = "members"
    ordering = ["full_name"]

    def get_queryset(self):
        queryset = Member.objects.order_by("full_name").prefetch_related(
            Prefetch("monthly_bills", queryset=MonthlyBill.objects.prefetch_related("payment_allocations"))
        )
        for member in queryset:
            outstanding = Decimal("0.00")
            for bill in member.monthly_bills.all():
                paid = sum((allocation.amount for allocation in bill.payment_allocations.all()), Decimal("0.00"))
                outstanding += max(bill.amount_due - paid, Decimal("0.00"))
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
        with transaction.atomic():
            phone = form.cleaned_data["phone_number"].strip()
            member = Member.objects.filter(phone_number=phone).first()
            if member and member.room_allocations.filter(date_to__isnull=True).exists():
                form.add_error("phone_number", "This person already has an active room allocation.")
                return render(request, "members/allocation_form.html", {"form": form})
            if member is None:
                member = Member.objects.create(
                    full_name=form.cleaned_data["person_name"].strip(),
                    phone_number=phone,
                    date_of_joining=form.cleaned_data["date_from"],
                    is_active=True,
                )
            else:
                member.full_name = form.cleaned_data["person_name"].strip()
                member.is_active = True
                member.save(update_fields=["full_name", "is_active", "updated_at"])
            allocation = RoomAllocation.objects.create(
                member=member,
                bed=form.cleaned_data["bed"],
                date_from=form.cleaned_data["date_from"],
            )
        messages.success(
            request,
            f"{member.full_name} added and assigned to Room {allocation.bed.room.room_number}.",
        )
        return redirect("members:allocation_list")
    return render(request, "members/allocation_form.html", {"form": form})


def allocation_end(request, pk):
    from django.shortcuts import get_object_or_404
    from django.utils import timezone
    allocation = get_object_or_404(RoomAllocation, pk=pk, date_to__isnull=True)
    if request.method == "POST":
        allocation.date_to = timezone.localdate()
        allocation.save(update_fields=["date_to"])
        messages.success(request, "Room allocation ended.")
    return redirect("members:allocation_list")
