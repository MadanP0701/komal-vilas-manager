from decimal import Decimal
from django.contrib import messages
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.forms import formset_factory
from members.models import Member
from .forms import MonthlyBillForm, PaymentForm, BillAllocationForm
from .models import MonthlyBill, Payment, PaymentAllocation


def bill_list(request):
    bills = MonthlyBill.objects.select_related("member").annotate(paid_total=Sum("paymentallocation__amount")).order_by("-billing_month", "member__full_name")
    return render(request, "payments/bill_list.html", {"bills": bills})


def bill_create(request):
    form = MonthlyBillForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Monthly bill created.")
        return redirect("payments:bill_list")
    return render(request, "payments/form.html", {"form": form, "title": "Create monthly bill"})


def payment_list(request):
    payments = Payment.objects.order_by("-payment_date", "-created_at")
    return render(request, "payments/payment_list.html", {"payments": payments})


def payment_create(request):
    member_id = request.GET.get("member") or request.POST.get("member")
    member = get_object_or_404(Member, pk=member_id) if member_id else None
    bills = MonthlyBill.objects.filter(member=member).order_by("billing_month") if member else MonthlyBill.objects.none()

    AllocationFormSet = formset_factory(BillAllocationForm, extra=0)
    if request.method == "POST":
        form = PaymentForm(request.POST)
        formset = AllocationFormSet(request.POST, form_kwargs={"member": member})
        if form.is_valid() and formset.is_valid():
            selected = []
            for allocation_form in formset:
                bill = allocation_form.cleaned_data.get("bill")
                amount = allocation_form.cleaned_data.get("amount")
                if amount and amount > 0:
                    selected.append((bill, amount))
            total = sum((amount for _, amount in selected), Decimal("0.00"))
            if not member or not selected:
                messages.error(request, "Choose a member and enter an amount for at least one bill.")
            elif total != form.cleaned_data["amount"]:
                messages.error(request, "Payment amount must equal the total of the bill allocations.")
            else:
                with transaction.atomic():
                    payment = form.save()
                    for bill, amount in selected:
                        already_paid = bill.paymentallocation_set.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
                        if amount + already_paid > bill.amount_due:
                            messages.error(request, f"Allocation exceeds the remaining balance for {bill}.")
                            transaction.set_rollback(True)
                            return render(request, "payments/payment_form.html", {
                                "form": form, "formset": formset, "member": member,
                                "members": Member.objects.filter(is_active=True).order_by("full_name")
                            })
                        PaymentAllocation.objects.create(payment=payment, bill=bill, amount=amount)
                messages.success(request, "Payment recorded and allocated.")
                return redirect("payments:payment_list")
    else:
        form = PaymentForm()
        formset = AllocationFormSet(
            initial=[{"bill": bill.pk} for bill in bills],
            form_kwargs={"member": member},
        )
    return render(request, "payments/payment_form.html", {
        "form": form, "formset": formset, "member": member, "members": Member.objects.filter(is_active=True).order_by("full_name")
    })


def member_dues(request, member_id):
    member = get_object_or_404(Member, pk=member_id)
    bills = MonthlyBill.objects.filter(member=member).annotate(paid=Sum("paymentallocation__amount")).order_by("billing_month")
    rows = []
    outstanding_total = Decimal("0.00")
    for bill in bills:
        paid = bill.paid or Decimal("0.00")
        due = bill.amount_due - paid
        outstanding_total += due
        rows.append({"bill": bill, "paid": paid, "due": due})
    return render(request, "payments/member_dues.html", {"member": member, "rows": rows, "outstanding_total": outstanding_total})
