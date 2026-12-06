
from decimal import Decimal

from django.contrib import messages
from django.db import transaction, models
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from apps.members.models import Member
from .forms import MonthlyBillForm, PaymentForm, BillAllocationForm
from .models import MonthlyBill, Payment, PaymentAllocation


def bill_list(request):
    from datetime import date

    # Default to the current month, while allowing the manager to inspect any
    # previous billing month without opening individual member records.
    today = timezone.localdate()
    selected_month = request.GET.get("month", today.strftime("%Y-%m"))
    try:
        year, month = [int(part) for part in selected_month.split("-")]
        month_start = date(year, month, 1)
        if month < 1 or month > 12:
            raise ValueError
    except (TypeError, ValueError):
        month_start = today.replace(day=1)
        selected_month = month_start.strftime("%Y-%m")
        year, month = month_start.year, month_start.month

    from calendar import monthrange
    from apps.rooms.models import RoomAllocation
    month_end = date(year, month, monthrange(year, month)[1])
    active_allocations = RoomAllocation.objects.filter(date_from__lte=month_end).filter(
        models.Q(date_to__isnull=True) | models.Q(date_to__gte=month_start)
    ).select_related("bed__room")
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
        "total_outstanding": total_due - total_paid,
        "tenant_count": len(bills),
        "paid_count": paid_count,
        "partial_count": partial_count,
        "unpaid_count": unpaid_count,
    })




def quick_mark_paid(request, bill_id):
    """Record the remaining balance as a real payment from any bill screen."""
    if request.method != "POST":
        return redirect("payments:bill_list")

    return_to = request.POST.get("return_to", "")
    if not url_has_allowed_host_and_scheme(return_to, allowed_hosts={request.get_host()}):
        return_to = ""

    method = request.POST.get("payment_method", "cash")
    valid_methods = {choice[0] for choice in Payment.PAYMENT_METHODS}
    if method not in valid_methods:
        method = "cash"

    with transaction.atomic():
        bill = get_object_or_404(
            MonthlyBill.objects.select_for_update().select_related("member"),
            pk=bill_id,
        )
        paid = (
            PaymentAllocation.objects.filter(bill=bill)
            .aggregate(total=Sum("amount"))["total"]
            or Decimal("0.00")
        )
        balance = max(bill.amount_due - paid, Decimal("0.00"))
        if balance <= 0:
            messages.info(request, f"{bill.member.full_name}'s {bill.billing_month:%B %Y} bill is already paid.")
        else:
            payment = Payment.objects.create(
                amount=balance,
                payment_method=method,
                payment_date=timezone.now(),
                notes=f"Quick marked as fully paid for {bill.billing_month:%B %Y}.",
            )
            PaymentAllocation.objects.create(payment=payment, bill=bill, amount=balance)
            messages.success(
                request,
                f"₹{balance:,.2f} recorded for {bill.member.full_name}. "
                f"{bill.billing_month:%B %Y} is now fully paid.",
            )

    if return_to:
        return redirect(return_to)
    return redirect("payments:bill_list")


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
    for payment in payments:
        payment.member_names = ", ".join(
            dict.fromkeys(a.bill.member.full_name for a in payment.allocations.all())
        ) or "—"
        payment.bill_months = ", ".join(
            dict.fromkeys(a.bill.billing_month.strftime("%b %Y") for a in payment.allocations.all())
        ) or "—"
    return render(request, "payments/payment_list.html", {"payments": payments})


def payment_create(request):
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
            selected = [
                (f.cleaned_data["bill"], f.cleaned_data["amount"])
                for f in formset
                if f.cleaned_data.get("bill")
                and f.cleaned_data.get("amount")
            ]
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
                        payment = form.save()
                        for bill, amount in selected:
                            PaymentAllocation.objects.create(
                                payment=payment, bill=bill, amount=amount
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

    return render(
        request,
        "payments/payment_form.html",
        {
            "form": form,
            "formset": formset,
            "member": member,
            "members": Member.objects.filter(is_active=True).order_by("full_name"),
        },
    )


def member_dues(request, member_id):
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
    created = 0
    skipped = 0
    allocations = RoomAllocation.objects.filter(date_from__lte=month_end).filter(
        models.Q(date_to__isnull=True) | models.Q(date_to__gte=month_start)
    ).select_related("member", "bed__room")
    with transaction.atomic():
        for allocation in allocations:
            if MonthlyBill.objects.filter(member=allocation.member, billing_month=month_start).exists():
                skipped += 1
                continue
            # Use the latest rent that became effective during or before the
            # billing month. This supports future-dated rent set mid-month;
            # this version bills a full monthly amount (no automatic proration).
            fee = RoomFeeHistory.objects.filter(
                room=allocation.bed.room, effective_from__lte=month_end
            ).order_by("-effective_from", "-created_at").first()
            if not fee:
                skipped += 1
                continue
            MonthlyBill.objects.create(member=allocation.member, room=allocation.bed.room, billing_month=month_start, amount_due=fee.monthly_fee)
            created += 1
    messages.success(request, f"Generated {created} bill(s) for {month_start:%B %Y}. {skipped} allocation(s) skipped (already billed or no rent set).")
    return redirect("payments:bill_list")
