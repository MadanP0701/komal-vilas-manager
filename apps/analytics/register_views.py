import csv
import io
import zipfile
from calendar import monthrange
from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from apps.branches.models import Branch
from apps.expenses.models import Expense
from apps.members.models import Member
from apps.payments.models import MonthlyBill, PaymentAllocation
from apps.rooms.models import Room, RoomAllocation


def _filters(request):
    today = timezone.localdate()
    month = request.GET.get("month", "")
    try:
        year, number = map(int, month.split("-"))
        start = date(year, number, 1)
    except (ValueError, TypeError):
        start = today.replace(day=1)
    end = date(start.year, start.month, monthrange(start.year, start.month)[1])
    branch_id = request.GET.get("branch", "")
    branches = Branch.objects.filter(is_active=True).order_by("name")
    branch = branches.filter(pk=branch_id).first() if branch_id.isdigit() else None
    return start, end, branches, branch


def registers(request):
    start, end, branches, branch = _filters(request)
    members = Member.objects.filter(is_active=True)
    if branch:
        members = members.filter(room_allocations__date_to__isnull=True,
                                 room_allocations__bed__room__floor__branch=branch).distinct()
    active_members = members.count()
    bills = MonthlyBill.objects.filter(billing_month__year=start.year, billing_month__month=start.month)
    if branch:
        ids = members.values_list("pk", flat=True)
        bills = bills.filter(member_id__in=ids)
    collected = PaymentAllocation.objects.filter(
        payment__payment_date__date__gte=start, payment__payment_date__date__lte=end)
    if branch:
        collected = collected.filter(bill__member_id__in=members.values_list("pk", flat=True))
    expenses = Expense.objects.filter(expense_date__gte=start, expense_date__lte=end)
    if branch:
        expenses = expenses.filter(expense_type="branch", branch=branch)
    rooms = Room.objects.filter(is_active=True, floor__branch__is_active=True)
    allocations = RoomAllocation.objects.filter(date_to__isnull=True, bed__is_active=True,
        bed__room__is_active=True, bed__room__floor__branch__is_active=True)
    if branch:
        rooms = rooms.filter(floor__branch=branch)
        allocations = allocations.filter(bed__room__floor__branch=branch)
    capacity = sum(rooms.values_list("capacity", flat=True))
    occupied = allocations.values("bed_id").distinct().count()
    context = {
        "branches": branches, "selected_branch": str(branch.pk) if branch else "",
        "month_value": start.strftime("%Y-%m"), "month_label": start.strftime("%B %Y"),
        "active_members": active_members, "bill_count": bills.count(),
        "collected": collected.aggregate(v=Sum("amount"))["v"] or Decimal("0"),
        "expense_total": expenses.aggregate(v=Sum("amount"))["v"] or Decimal("0"),
        "capacity": capacity, "occupied": occupied, "available": max(capacity-occupied, 0),
    }
    return render(request, "analytics/registers.html", context)


def _csv_bytes(headers, rows):
    s = io.StringIO()
    writer = csv.writer(s)
    writer.writerow(headers)
    writer.writerows(rows)
    return s.getvalue().encode("utf-8-sig")


def registers_export(request):
    start, end, branches, branch = _filters(request)
    member_qs = Member.objects.all().order_by("full_name")
    if branch:
        member_qs = member_qs.filter(room_allocations__date_to__isnull=True,
            room_allocations__bed__room__floor__branch=branch).distinct()
    member_rows=[]
    for m in member_qs:
        active_alloc=m.room_allocations.filter(date_to__isnull=True).select_related(
            "bed__room__floor__branch").first()
        member_rows.append([m.pk,m.full_name,m.phone_number,m.guardian_name,m.guardian_phone,
            m.permanent_address,m.date_of_joining,m.is_active,
            active_alloc.bed.room.floor.branch.name if active_alloc else "",
            active_alloc.bed.room.room_number if active_alloc else ""])
    bills=MonthlyBill.objects.filter(billing_month__year=start.year,billing_month__month=start.month).select_related("member")
    if branch: bills=bills.filter(member__in=member_qs)
    rent_rows=[]
    for b in bills:
        paid=b.payment_allocations.aggregate(v=Sum("amount"))["v"] or Decimal("0")
        rent_rows.append([b.billing_month,b.member.full_name,b.amount_due,paid,max(b.amount_due-paid,Decimal("0"))])
    pays=PaymentAllocation.objects.filter(payment__payment_date__date__gte=start,
        payment__payment_date__date__lte=end).select_related("payment","bill__member")
    if branch: pays=pays.filter(bill__member__in=member_qs)
    payment_rows=[[p.payment.payment_date,p.bill.member.full_name,p.payment.payment_method,
        p.payment.transaction_reference,p.amount,p.payment.notes] for p in pays.order_by("payment__payment_date")]
    exp=Expense.objects.filter(expense_date__gte=start,expense_date__lte=end).select_related("branch","category")
    if branch: exp=exp.filter(expense_type="branch",branch=branch)
    expense_rows=[[e.expense_date,e.get_expense_type_display(),e.branch.name if e.branch else "Shared",
        e.category.name,e.description,e.amount,e.get_payment_method_display()] for e in exp.order_by("expense_date")]
    rooms=Room.objects.filter(is_active=True).select_related("floor__branch").prefetch_related("beds__allocations__member")
    if branch: rooms=rooms.filter(floor__branch=branch)
    occupancy_rows=[]
    for room in rooms:
        active=RoomAllocation.objects.filter(bed__room=room,date_to__isnull=True).select_related("member")
        names=[a.member.full_name for a in active]
        occupancy_rows.append([room.floor.branch.name,room.floor.floor_number,room.room_number,
            room.capacity,len(names),max(room.capacity-len(names),0),", ".join(names)])
    sheets={
        "Member_Register.csv":_csv_bytes(["Member ID","Full Name","Phone","Guardian","Guardian Phone","Address","Joining Date","Active","Branch","Room"],member_rows),
        "Monthly_Rent_Register.csv":_csv_bytes(["Billing Month","Member","Rent Due","Paid","Outstanding"],rent_rows),
        "Payment_Collection.csv":_csv_bytes(["Payment Date","Member","Method","Reference","Allocated Amount","Notes"],payment_rows),
        "Expense_Register.csv":_csv_bytes(["Date","Type","Branch","Category","Description","Amount","Method"],expense_rows),
        "Room_Occupancy.csv":_csv_bytes(["Branch","Floor","Room","Capacity","Occupied","Vacant","Occupants"],occupancy_rows),
    }
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        for name,data in sheets.items(): z.writestr(name,data)
    response=HttpResponse(buf.getvalue(),content_type="application/zip")
    response["Content-Disposition"]=f'attachment; filename="Komal_Vilas_Registers_{start:%Y_%m}.zip"'
    return response
