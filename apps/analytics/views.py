from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Sum, Q
from django.shortcuts import render
from django.utils import timezone

from apps.branches.models import Branch
from apps.expenses.models import Expense
from apps.members.models import Member
from apps.payments.models import MonthlyBill, PaymentAllocation
from apps.rooms.models import Room, RoomAllocation


def _month_bounds(value):
    """Return first and last date for YYYY-MM, falling back to current month."""
    today = timezone.localdate()
    try:
        year, month = [int(part) for part in value.split("-", 1)]
        first = date(year, month, 1)
    except (AttributeError, TypeError, ValueError):
        first = today.replace(day=1)
    last = date(first.year, first.month, monthrange(first.year, first.month)[1])
    return first, last


def _money(value):
    return value if value is not None else Decimal("0.00")


def dashboard(request):
    today = timezone.localdate()
    selected_month = request.GET.get("month", "")
    month_start, month_end = _month_bounds(selected_month)
    selected_branch = request.GET.get("branch", "")

    branches = Branch.objects.filter(is_active=True).order_by("name")
    branch = None
    if selected_branch.isdigit():
        branch = branches.filter(pk=int(selected_branch)).first()

    bills = MonthlyBill.objects.filter(
        billing_month__year=month_start.year,
        billing_month__month=month_start.month,
    )
    allocations = PaymentAllocation.objects.filter(
        payment__payment_date__date__gte=month_start,
        payment__payment_date__date__lte=month_end,
    )
    expenses = Expense.objects.filter(
        expense_date__gte=month_start,
        expense_date__lte=month_end,
    )

    if branch:
        # Branch attribution is based on the member's current active room allocation.
        # Historical branch attribution is not stored in the present schema.
        branch_member_ids = RoomAllocation.objects.filter(
            bed__room__floor__branch=branch,
            date_to__isnull=True,
        ).values_list("member_id", flat=True)
        bills = bills.filter(member_id__in=branch_member_ids)
        allocations = allocations.filter(bill__member_id__in=branch_member_ids)
        # Shared expenses remain central business expenses; do not allocate them
        # to a branch simply because a branch filter is selected.
        expenses = expenses.filter(
            Q(expense_type="shared") | Q(expense_type="branch", branch=branch)
        )

    billed_total = _money(bills.aggregate(total=Sum("amount_due"))["total"])
    collected_total = _money(allocations.aggregate(total=Sum("amount"))["total"])
    outstanding_total = Decimal("0.00")
    for bill in bills:
        paid = _money(bill.payment_allocations.aggregate(total=Sum("amount"))["total"])
        outstanding_total += max(bill.amount_due - paid, Decimal("0.00"))

    branch_expenses = expenses.filter(expense_type="branch")
    shared_expenses = expenses.filter(expense_type="shared")
    branch_expense_total = _money(branch_expenses.aggregate(total=Sum("amount"))["total"])
    shared_expense_total = _money(shared_expenses.aggregate(total=Sum("amount"))["total"])
    total_expenses = branch_expense_total + shared_expense_total
    operating_surplus = collected_total - total_expenses
    collection_rate = (
        (collected_total / billed_total * 100).quantize(Decimal("0.1"))
        if billed_total else Decimal("0.0")
    )

    room_qs = Room.objects.filter(is_active=True, floor__branch__is_active=True)
    allocation_qs = RoomAllocation.objects.filter(
        date_to__isnull=True,
        bed__is_active=True,
        bed__room__is_active=True,
        bed__room__floor__branch__is_active=True,
    )
    if branch:
        room_qs = room_qs.filter(floor__branch=branch)
        allocation_qs = allocation_qs.filter(bed__room__floor__branch=branch)

    capacity = sum(room_qs.values_list("capacity", flat=True))
    occupied = allocation_qs.values("bed_id").distinct().count()
    available = max(capacity - occupied, 0)
    occupancy_rate = round((occupied / capacity) * 100, 1) if capacity else 0

    branch_rows = []
    for item in branches:
        if branch and item.pk != branch.pk:
            continue
        item_rooms = Room.objects.filter(is_active=True, floor__branch=item)
        item_capacity = sum(item_rooms.values_list("capacity", flat=True))
        item_occupied = RoomAllocation.objects.filter(
            date_to__isnull=True,
            bed__is_active=True,
            bed__room__is_active=True,
            bed__room__floor__branch=item,
        ).values("bed_id").distinct().count()
        item_expenses = _money(
            Expense.objects.filter(
                branch=item,
                expense_type="branch",
                expense_date__gte=month_start,
                expense_date__lte=month_end,
            ).aggregate(total=Sum("amount"))["total"]
        )
        branch_rows.append({
            "branch": item,
            "capacity": item_capacity,
            "occupied": item_occupied,
            "occupancy": round(item_occupied / item_capacity * 100, 1) if item_capacity else 0,
            "expenses": item_expenses,
        })

    trend_rows = []
    for offset in range(5, -1, -1):
        year = month_start.year
        month = month_start.month - offset
        while month <= 0:
            month += 12
            year -= 1
        first = date(year, month, 1)
        last = date(year, month, monthrange(year, month)[1])
        paid = PaymentAllocation.objects.filter(
            payment__payment_date__date__gte=first,
            payment__payment_date__date__lte=last,
        )
        exp = Expense.objects.filter(expense_date__gte=first, expense_date__lte=last)
        if branch:
            member_ids = RoomAllocation.objects.filter(
                bed__room__floor__branch=branch,
                date_to__isnull=True,
            ).values_list("member_id", flat=True)
            paid = paid.filter(bill__member_id__in=member_ids)
            exp = exp.filter(expense_type="branch", branch=branch)
        collected = _money(paid.aggregate(total=Sum("amount"))["total"])
        spent = _money(exp.aggregate(total=Sum("amount"))["total"])
        trend_rows.append({
            "label": first.strftime("%b %y"),
            "collected": collected,
            "expenses": spent,
        })

    max_trend = max(
        [max(row["collected"], row["expenses"]) for row in trend_rows] or [Decimal("1")],
    )
    if max_trend <= 0:
        max_trend = Decimal("1")
    for row in trend_rows:
        row["collected_width"] = float(row["collected"] / max_trend * 100)
        row["expenses_width"] = float(row["expenses"] / max_trend * 100)

    member_count = (
        Member.objects.filter(is_active=True, room_allocations__date_to__isnull=True,
                              room_allocations__bed__room__floor__branch=branch).distinct().count()
        if branch else Member.objects.filter(is_active=True).count()
    )

    context = {
        "today": today,
        "month_value": month_start.strftime("%Y-%m"),
        "month_label": month_start.strftime("%B %Y"),
        "branches": branches,
        "selected_branch": str(branch.pk) if branch else "",
        "selected_branch_name": branch.name if branch else "All branches",
        "billed_total": billed_total,
        "collected_total": collected_total,
        "outstanding_total": outstanding_total,
        "branch_expense_total": branch_expense_total,
        "shared_expense_total": shared_expense_total,
        "total_expenses": total_expenses,
        "operating_surplus": operating_surplus,
        "collection_rate": collection_rate,
        "capacity": capacity,
        "occupied": occupied,
        "available": available,
        "occupancy_rate": occupancy_rate,
        "active_members": member_count,
        "branch_rows": branch_rows,
        "trend_rows": trend_rows,
        "max_trend": max_trend,
    }
    return render(request, "analytics/dashboard.html", context)


def overview(request):
    """Operational landing page backed by current database records."""
    from django.db.models import Sum
    from apps.branches.models import Branch
    from apps.rooms.models import Room

    active_branches = Branch.objects.filter(is_active=True).count()
    active_members = Member.objects.filter(is_active=True).count()
    active_rooms = Room.objects.filter(is_active=True, floor__branch__is_active=True)
    total_capacity = sum(active_rooms.values_list("capacity", flat=True))
    occupied_places = RoomAllocation.objects.filter(
        date_to__isnull=True,
        bed__is_active=True,
        bed__room__is_active=True,
        bed__room__floor__branch__is_active=True,
    ).values("bed_id").distinct().count()
    available_places = max(total_capacity - occupied_places, 0)
    occupancy = round(occupied_places / total_capacity * 100, 1) if total_capacity else 0

    context = {
        "active_branches": active_branches,
        "active_members": active_members,
        "active_rooms": active_rooms.count(),
        "total_capacity": total_capacity,
        "occupied_places": occupied_places,
        "available_places": available_places,
        "occupancy": occupancy,
    }
    return render(request, "analytics/overview.html", context)


from .register_views import registers, registers_export
