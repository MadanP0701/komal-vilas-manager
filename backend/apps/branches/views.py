from calendar import monthrange
from datetime import date
from decimal import Decimal

from django.db import models
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import Branch, Floor
from .forms import BranchForm, FloorForm
from apps.payments.models import MonthlyBill
from apps.rooms.models import RoomAllocation
from apps.payments.services import ensure_month_bills


def _selected_month(request):
    try:
        year, month = map(int, request.GET.get('month', '').split('-'))
        return date(year, month, 1)
    except (TypeError, ValueError):
        return timezone.localdate().replace(day=1)


def _branch_floor_dues(branch, month_start):
    """Attribute outstanding bills to their saved room snapshot. Older/manual bills
    without a snapshot fall back to the member's allocation overlapping this month.
    """
    month_end = date(month_start.year, month_start.month, monthrange(month_start.year, month_start.month)[1])
    allocations = RoomAllocation.objects.filter(
        date_from__lte=month_end,
    ).filter(models.Q(date_to__isnull=True) | models.Q(date_to__gte=month_start)).select_related('member', 'bed__room__floor').order_by('-date_from')
    current_location = {}
    for allocation in allocations:
        current_location.setdefault(allocation.member_id, allocation.bed.room.floor_id)
    snapshot_date = min(month_end, timezone.localdate())
    snapshot_allocations = RoomAllocation.objects.filter(
        date_from__lte=snapshot_date,
    ).filter(models.Q(date_to__isnull=True) | models.Q(date_to__gte=snapshot_date)).select_related('bed__room__floor')
    floors = list(branch.floors.all().order_by('floor_number'))
    floor_map = {f.pk: f for f in floors}
    for floor in floors:
        floor.outstanding = Decimal('0.00')
        floor.occupied = 0
    for allocation in snapshot_allocations:
        if allocation.bed.room.floor.branch_id == branch.pk and allocation.bed.room.floor_id in floor_map:
            floor_map[allocation.bed.room.floor_id].occupied += 1
    bills = MonthlyBill.objects.filter(billing_month=month_start).select_related('room__floor').prefetch_related('payment_allocations')
    branch_due = Decimal('0.00')
    for bill in bills:
        floor_id = bill.room.floor_id if bill.room_id else current_location.get(bill.member_id)
        if floor_id not in floor_map:
            continue
        if bill.room_id and bill.room.floor.branch_id != branch.pk:
            continue
        paid = sum((p.amount for p in bill.payment_allocations.all()), Decimal('0.00'))
        due = max(bill.amount_due - paid, Decimal('0.00'))
        floor_map[floor_id].outstanding += due
        branch_due += due
    return floors, branch_due


def branch_list(request):
    month = _selected_month(request)
    ensure_month_bills(month)
    branches = Branch.objects.all().prefetch_related('floors__rooms').order_by('name')
    for branch in branches:
        branch.floors_for_display, branch.outstanding = _branch_floor_dues(branch, month)
        branch.room_count = sum(f.rooms.count() for f in branch.floors_for_display)
    return render(request, 'branches/branch_list.html', {
        'branches': branches, 'selected_month': month,
        'month_value': month.strftime('%Y-%m'),
    })


def branch_add(request):
    form = BranchForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        branch = form.save()
        return redirect('branches:branch_detail', pk=branch.pk)
    return render(request, 'branches/form.html', {'form': form, 'title': 'Add branch'})


def branch_detail(request, pk):
    branch = get_object_or_404(Branch, pk=pk)
    month = _selected_month(request)
    ensure_month_bills(month)
    floors, branch_due = _branch_floor_dues(branch, month)
    return render(request, 'branches/branch_detail.html', {
        'branch': branch, 'floors': floors, 'branch_due': branch_due,
        'selected_month': month, 'month_value': month.strftime('%Y-%m'),
    })


def floor_add(request, branch_pk):
    branch = get_object_or_404(Branch, pk=branch_pk)
    form = FloorForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        floor = form.save(commit=False)
        floor.branch = branch
        if Floor.objects.filter(branch=branch, floor_number=floor.floor_number).exists():
            form.add_error('floor_number', 'This floor number already exists in the branch.')
            return render(request, 'branches/form.html', {'form': form, 'title': f'Add floor · {branch.name}'})
        floor.save()
        return redirect('branches:floor_detail', pk=floor.pk)
    return render(request, 'branches/form.html', {'form': form, 'title': f'Add floor · {branch.name}'})


def floor_detail(request, pk):
    floor = get_object_or_404(Floor.objects.select_related('branch'), pk=pk)
    month = _selected_month(request)
    ensure_month_bills(month)
    floors, branch_due = _branch_floor_dues(floor.branch, month)
    floor = next((f for f in floors if f.pk == floor.pk), floor)
    rooms = floor.rooms.all().order_by('room_number')
    return render(request, 'branches/floor_detail.html', {
        'floor': floor, 'rooms': rooms, 'selected_month': month,
        'month_value': month.strftime('%Y-%m'), 'branch_due': branch_due,
    })
