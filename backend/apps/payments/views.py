
from decimal import Decimal

from django.contrib import messages
from django.db import transaction, models
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render

from apps.members.models import Member
from .forms import MonthlyBillForm, PaymentForm, BillAllocationForm
from .models import MonthlyBill, Payment, PaymentAllocation
from .services import ensure_month_bills, settle_bill


def bill_list(request):
    from datetime import date
    from django.utils import timezone

    # Default to the current local month, while allowing the manager to inspect
    # any previous billing month without opening individual member records.
    selected_month = request.GET.get("month", timezone.localdate().strftime("%Y-%m"))
    try:
        year, month = [int(part) for part in selected_month.split("-")]
        if month < 1 or month > 12 or year < 2000 or year > 2100:
            raise ValueError
        month_start = date(year, month, 1)
    except (TypeError, ValueError):
        month_start = timezone.localdate().replace(day=1)
        year, month = month_start.year, month_start.month
        selected_month = month_start.strftime("%Y-%m")

    from calendar import monthrange
    from apps.rooms.models import RoomAllocation
    month_end = date(year, month, monthrange(year, month)[1])
    ensure_month_bills(month_start)
    active_allocations = RoomAllocation.objects.filter(date_from__lte=month_end).filter(
        models.Q(date_to__isnull=True) | models.Q(date_to__gte=month_start)
    ).select_related("bed__room").order_by("-date_from", "-pk")
    room_by_member = {}
    for allocation in active_allocations:
        room_by_member.setdefault(
            allocation.member_id,
            f"Room {allocation.bed.room.room_number} · Bed {allocation.bed.bed_number}"
        )

    bills = list(
        MonthlyBill.objects.filter(billing_month=month_start)
        .select_related("member")
        .annotate(paid_total=Sum("payment_allocations__amount"))
        .order_by("member__full_name")
    )
    total_due = Decimal("0.00")
    total_paid = Decimal("0.00")
    pending_bills = []
    paid_count = 0
    partial_count = 0
    unpaid_count = 0

    for bill in bills:
        bill.room_label = room_by_member.get(bill.member_id, "—")
        bill.paid_total = bill.paid_total or Decimal("0.00")
        bill.outstanding = max(bill.amount_due - bill.paid_total, Decimal("0.00"))
        total_due += bill.amount_due
        total_paid += bill.paid_total
        if bill.outstanding == 0:
            bill.payment_status = "Paid"
            paid_count += 1
        elif bill.paid_total > 0:
            bill.payment_status = "Partially paid"
            partial_count += 1
            pending_bills.append(bill)
        else:
            bill.payment_status = "Unpaid"
            unpaid_count += 1
            pending_bills.append(bill)

    return render(request, "payments/bill_list.html", {
        "bills": bills,
        "pending_bills": pending_bills,
        "selected_month": selected_month,
        "total_due": total_due,
        "total_paid": total_paid,
        "total_outstanding": max(total_due - total_paid, Decimal("0.00")),
        "tenant_count": len(bills),
        "paid_count": paid_count,
        "partial_count": partial_count,
        "unpaid_count": unpaid_count,
    })


def bill_create(request):
    form = MonthlyBillForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Monthly bill created.")
        return redirect("payments:bill_list")
    return render(
        request,
        "payments/form.html",
        {"form": form, "title": "Create monthly bill"},
    )


def payment_list(request):
    payments = Payment.objects.prefetch_related(
        "allocations__bill__member"
    ).order_by("-payment_date", "-created_at")
    return render(request, "payments/payment_list.html", {"payments": payments})


def bill_mark_paid(request, bill_id):
    if request.method != "POST":
        return redirect("payments:bill_list")
    get_object_or_404(MonthlyBill, pk=bill_id)
    bill, payment, created = settle_bill(bill_id)
    if created:
        messages.success(request, f"{bill.member.full_name}'s {bill.billing_month:%B %Y} bill settled. ₹{payment.amount:,.2f} recorded as a real payment.")
    else:
        messages.info(request, "This bill is already fully paid. No duplicate payment was created.")
    destination = request.POST.get("next", "")
    if destination.startswith(("/register/", "/rooms/", "/payments/", "/members/")):
        return redirect(destination)
    return redirect("payments:bill_list")


def payment_create(request):
    from django.utils import timezone
    ensure_month_bills(timezone.localdate().replace(day=1))
    member_id = request.GET.get("member") or request.POST.get("member")
    member = get_object_or_404(Member, pk=member_id) if member_id else None

    from django.forms import formset_factory
    AllocationFormSet = formset_factory(BillAllocationForm, extra=0)

    if request.method == "POST":
        form = PaymentForm(request.POST)
        formset = AllocationFormSet(
            request.POST, form_kwargs={"member": member}
        )

        if form.is_valid() and formset.is_valid():
            grouped = {}
            for f in formset:
                bill = f.cleaned_data.get("bill")
                amount = f.cleaned_data.get("amount")
                if bill and amount:
                    grouped[bill.pk] = (bill, grouped.get(bill.pk, (bill, Decimal("0.00")))[1] + amount)
            selected = list(grouped.values())
            total = sum((amount for _, amount in selected), Decimal("0.00"))

            if not member or not selected:
                messages.error(request, "Choose a member and allocate the payment.")
            elif total != form.cleaned_data["amount"]:
                messages.error(request, "Payment amount must equal total allocations.")
            else:
                # Validate every bill balance before creating anything. This avoids
                # a server error and guarantees an all-or-nothing payment allocation.
                over_limit = None
                for bill, amount in selected:
                    paid = (
                        PaymentAllocation.objects.filter(bill=bill)
                        .aggregate(total=Sum("amount"))["total"]
                        or Decimal("0.00")
                    )
                    if paid + amount > bill.amount_due:
                        over_limit = bill
                        break
                if over_limit:
                    messages.error(request, f"Allocation exceeds the remaining balance for {over_limit}.")
                else:
                    with transaction.atomic():
                        locked_bills = {
                            b.pk: b for b in MonthlyBill.objects.select_for_update().filter(
                                pk__in=[bill.pk for bill, _ in selected]
                            )
                        }
                        for bill, amount in selected:
                            current = locked_bills[bill.pk]
                            paid_now = PaymentAllocation.objects.filter(bill=current).aggregate(
                                total=Sum("amount")
                            )["total"] or Decimal("0.00")
                            if paid_now + amount > current.amount_due:
                                messages.error(request, f"The balance for {current} changed. Refresh and try again.")
                                return redirect("payments:bill_list")
                        payment = form.save()
                        for bill, amount in selected:
                            PaymentAllocation.objects.create(
                                payment=payment, bill=locked_bills[bill.pk], amount=amount
                            )
                    messages.success(request, "Payment recorded.")
                    return redirect("payments:payment_list")
    else:
        form = PaymentForm()
        bills = (
            MonthlyBill.objects.filter(member=member).order_by("billing_month")
            if member else MonthlyBill.objects.none()
        )
        formset = AllocationFormSet(
            initial=[{"bill": bill.pk} for bill in bills],
            form_kwargs={"member": member},
        )
    bill_map = {}
    if member:
        bill_rows = MonthlyBill.objects.filter(member=member).annotate(
            paid_total=Sum("payment_allocations__amount")
        )
        bill_map = {b.pk: b for b in bill_rows}
    for allocation_form in formset:
        bill_id = allocation_form["bill"].value()
        bill_obj = bill_map.get(int(bill_id)) if str(bill_id or "").isdigit() else None
        allocation_form.bill_obj = bill_obj
        if bill_obj:
            bill_obj.paid_total = bill_obj.paid_total or Decimal("0.00")
            bill_obj.balance = max(bill_obj.amount_due - bill_obj.paid_total, Decimal("0.00"))

    return render(
        request,
        "payments/payment_form.html",
        {
            "form": form,
            "formset": formset,
            "member": member,
            "members": Member.objects.order_by("full_name"),
        },
    )


def member_dues(request, member_id):
    from django.utils import timezone
    ensure_month_bills(timezone.localdate().replace(day=1))
    member = get_object_or_404(Member, pk=member_id)
    bills = MonthlyBill.objects.filter(member=member).annotate(
        paid_total=Sum("payment_allocations__amount")
    ).order_by("billing_month")
    rows = []
    outstanding_total = Decimal("0.00")

    for bill in bills:
        paid = bill.paid_total or Decimal("0.00")
        due = max(bill.amount_due - paid, Decimal("0.00"))
        outstanding_total += due
        rows.append({"bill": bill, "paid": paid, "due": due})

    return render(
        request,
        "payments/member_dues.html",
        {
            "member": member,
            "rows": rows,
            "outstanding_total": outstanding_total,
        },
    )


def generate_monthly_bills(request):
    from calendar import monthrange
    from datetime import date
    from apps.rooms.models import RoomAllocation, RoomFeeHistory
    if request.method != "POST":
        return redirect("payments:bill_list")
    try:
        year, month = [int(part) for part in request.POST.get("month", "").split("-")]
        month_start = date(year, month, 1)
        month_end = date(year, month, monthrange(year, month)[1])
    except (TypeError, ValueError):
        messages.error(request, "Choose a valid billing month.")
        return redirect("payments:bill_list")
    from .services import ensure_month_bills
    created = ensure_month_bills(month_start)
    allocations_count = RoomAllocation.objects.filter(
        date_from__lte=month_end
    ).filter(models.Q(date_to__isnull=True) | models.Q(date_to__gte=month_start)).count()
    skipped = max(allocations_count - created, 0)
    messages.success(request, f"Generated {created} bill(s) for {month_start:%B %Y}. {skipped} allocation(s) skipped (already billed or no rent set).")
    return redirect("payments:bill_list")
