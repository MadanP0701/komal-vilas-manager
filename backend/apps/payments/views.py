
from decimal import Decimal

from django.contrib import messages
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render

from apps.members.models import Member
from .forms import MonthlyBillForm, PaymentForm, BillAllocationForm
from .models import MonthlyBill, Payment, PaymentAllocation


def bill_list(request):
    bills = MonthlyBill.objects.select_related("member").annotate(
        paid_total=Sum("payment_allocations__amount")
    ).order_by("-billing_month", "member__full_name")
    for bill in bills:
        bill.paid_total = bill.paid_total or Decimal("0.00")
    return render(request, "payments/bill_list.html", {"bills": bills})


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
    payments = Payment.objects.order_by("-payment_date", "-created_at")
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
        due = bill.amount_due - paid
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
