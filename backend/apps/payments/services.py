from calendar import monthrange
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.rooms.models import RoomAllocation, RoomFeeHistory
from .models import MonthlyBill, Payment, PaymentAllocation


def month_bounds(month_start):
    month_start = month_start.replace(day=1)
    return month_start, date(month_start.year, month_start.month,
                             monthrange(month_start.year, month_start.month)[1])


def rent_for_room(room, month_start, cutoff=None):
    _, month_end = month_bounds(month_start)
    cutoff = cutoff or month_end
    return RoomFeeHistory.objects.filter(
        room=room, effective_from__lte=cutoff
    ).order_by('-effective_from', '-created_at', '-pk').first()


def ensure_bill_for_allocation(allocation, month_start=None):
    """Create one full per-tenant bill for an allocation active in the month.
    Existing bills are immutable here: rent changes never rewrite issued bills.
    """
    month_start = (month_start or timezone.localdate()).replace(day=1)
    month_start, month_end = month_bounds(month_start)
    if allocation.date_from > month_end or (allocation.date_to and allocation.date_to < month_start):
        return None, False
    today = timezone.localdate()
    if month_start.year == today.year and month_start.month == today.month:
        if allocation.date_from > today:
            return None, False
    cutoff = month_end
    today = timezone.localdate()
    if month_start.year == today.year and month_start.month == today.month:
        cutoff = min(today, allocation.date_to or today)
    elif allocation.date_to:
        cutoff = min(month_end, allocation.date_to)
    fee = rent_for_room(allocation.bed.room, month_start, cutoff=cutoff)
    if not fee:
        return None, False
    return MonthlyBill.objects.get_or_create(
        member=allocation.member,
        billing_month=month_start,
        defaults={'room': allocation.bed.room, 'amount_due': fee.monthly_fee},
    )


def ensure_month_bills(month_start):
    month_start, month_end = month_bounds(month_start)
    allocations_qs = RoomAllocation.objects.filter(
        date_from__lte=month_end
    ).filter(Q(date_to__isnull=True) | Q(date_to__gte=month_start))
    today = timezone.localdate()
    if month_start.year == today.year and month_start.month == today.month:
        allocations_qs = allocations_qs.filter(date_from__lte=today)
    allocations = allocations_qs.select_related(
        'member', 'bed__room'
    ).order_by('member_id', '-date_from', '-pk')
    created = 0
    seen = set()
    for allocation in allocations:
        if allocation.member_id in seen:
            continue
        seen.add(allocation.member_id)
        _, was_created = ensure_bill_for_allocation(allocation, month_start)
        created += int(was_created)
    return created


@transaction.atomic
def settle_bill(bill_id, payment_date=None):
    """Settle only the remaining balance; safe to call repeatedly."""
    bill = MonthlyBill.objects.select_for_update().select_related('member').get(pk=bill_id)
    paid = PaymentAllocation.objects.filter(bill=bill).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    balance = max(bill.amount_due - paid, Decimal('0.00'))
    if balance <= 0:
        return bill, None, False
    payment = Payment.objects.create(
        amount=balance,
        payment_method='other',
        payment_date=payment_date or timezone.now(),
        notes=f'Quick marked as paid · {bill.member.full_name} · {bill.billing_month:%B %Y}. Payment method not specified.',
    )
    PaymentAllocation.objects.create(payment=payment, bill=bill, amount=balance)
    return bill, payment, True
