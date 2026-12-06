from datetime import date
from decimal import Decimal
from django.contrib import messages
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from apps.members.models import Member
from apps.payments.models import MonthlyBill, Payment, PaymentAllocation
from apps.expenses.models import Expense
from apps.rooms.models import RoomAllocation, RoomFeeHistory, Room


def _money(value):
    return value if value is not None else Decimal("0.00")


def register_home(request):
    tab = request.GET.get("tab", "payments")
    if tab not in {"members", "payments", "bills", "expenses", "occupancy"}:
        tab = "payments"
    search = request.GET.get("q", "").strip()[:100]

    members = Member.objects.all().order_by("full_name")
    if search:
        members = members.filter(full_name__icontains=search) | members.filter(phone_number__icontains=search)
    payments = Payment.objects.prefetch_related(
        "allocations__bill__member"
    ).order_by("-payment_date", "-created_at")
    bills = MonthlyBill.objects.select_related("member").annotate(
        paid_total=Sum("payment_allocations__amount")
    ).order_by("-billing_month", "member__full_name")
    expenses = Expense.objects.select_related("branch", "category").order_by("-expense_date", "-created_at")
    occupancy = RoomAllocation.objects.select_related(
        "member", "bed__room__floor__branch"
    ).order_by("-date_from")

    if search:
        payments = payments.filter(transaction_reference__icontains=search) | payments.filter(notes__icontains=search)
        bills = bills.filter(member__full_name__icontains=search)
        expenses = expenses.filter(description__icontains=search) | expenses.filter(category__name__icontains=search)
        occupancy = occupancy.filter(member__full_name__icontains=search)

    bills = list(bills[:500])
    for bill in bills:
        bill.paid_total = _money(bill.paid_total)
        bill.balance_total = max(bill.amount_due - bill.paid_total, Decimal("0.00"))

    payments = list(payments[:500])
    for payment in payments:
        payment.member_names = ", ".join(
            dict.fromkeys(a.bill.member.full_name for a in payment.allocations.all())
        ) or "—"
        payment.bill_months = ", ".join(
            dict.fromkeys(a.bill.billing_month.strftime("%b %Y") for a in payment.allocations.all())
        ) or "—"

    context = {
        "tab": tab, "search": search,
        "members": members[:500], "payments": payments,
        "bills": bills, "expenses": expenses[:500],
        "occupancy": occupancy[:500],
        "member_count": Member.objects.count(),
        "payment_count": Payment.objects.count(),
        "bill_count": MonthlyBill.objects.count(),
        "expense_count": Expense.objects.count(),
        "updated_at": timezone.localtime(),
    }
    return render(request, "registers/register.html", context)


def export_workbook(request):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
    except ImportError:
        return HttpResponse(
            "Excel export needs openpyxl. Run: pip install openpyxl",
            status=503, content_type="text/plain"
        )

    wb = Workbook()
    wb.remove(wb.active)
    sheets = [
        ("Members", ["Name", "Phone", "Alternate phone", "Email", "Gender", "Joined", "Active", "Notes"],
         Member.objects.all().order_by("full_name"),
         lambda x: [x.full_name, x.phone_number, x.alternate_phone, x.email, x.gender, x.date_of_joining, "Yes" if x.is_active else "No", x.notes]),
        ("Payments", ["Payment date", "Amount (INR)", "Method", "Reference", "Notes"],
         Payment.objects.all().order_by("-payment_date"),
         lambda x: [timezone.localtime(x.payment_date).replace(tzinfo=None), float(x.amount), x.get_payment_method_display(), x.transaction_reference, x.notes]),
        ("Monthly bills", ["Member", "Billing month", "Amount due (INR)", "Paid (INR)", "Balance (INR)"],
         MonthlyBill.objects.select_related("member").annotate(paid_total=Sum("payment_allocations__amount")).all().order_by("-billing_month"),
         lambda x: [x.member.full_name, x.billing_month, float(x.amount_due),
                    float(_money(x.paid_total)),
                    float(max(x.amount_due - _money(x.paid_total), Decimal("0.00")))]),
        ("Expenses", ["Date", "Type", "Branch", "Category", "Amount (INR)", "Payment method", "Description"],
         Expense.objects.select_related("branch", "category").all().order_by("-expense_date"),
         lambda x: [x.expense_date, x.get_expense_type_display(), x.branch.name if x.branch else "Shared",
                    x.category.name, float(x.amount), x.get_payment_method_display(), x.description]),
        ("Room pricing", ["Branch", "Floor", "Room", "Monthly rent (INR)", "Effective from", "Recorded at"],
         RoomFeeHistory.objects.select_related("room__floor__branch").order_by("room__floor__branch__name", "room__room_number", "-effective_from"),
         lambda x: [x.room.floor.branch.name, x.room.floor.floor_number, x.room.room_number, float(x.monthly_fee), x.effective_from, timezone.localtime(x.created_at).replace(tzinfo=None)]),
        ("Branches & rooms", ["Branch", "Address", "Floor", "Room", "Capacity", "Active"],
         Room.objects.select_related("floor__branch").order_by("floor__branch__name", "floor__floor_number", "room_number"),
         lambda x: [x.floor.branch.name, x.floor.branch.address, x.floor.floor_number, x.room_number, x.capacity, "Yes" if x.is_active else "No"]),
        ("Occupancy", ["Member", "Phone", "Branch", "Floor", "Room", "Bed", "From", "To", "Status"],
         RoomAllocation.objects.select_related("member", "bed__room__floor__branch").all().order_by("-date_from"),
         lambda x: [x.member.full_name, x.member.phone_number, x.bed.room.floor.branch.name,
                    x.bed.room.floor.floor_number, x.bed.room.room_number, x.bed.bed_number,
                    x.date_from, x.date_to or "", "Active" if x.date_to is None else "Ended"]),
    ]
    for title, headers, queryset, mapper in sheets:
        ws = wb.create_sheet(title)
        ws.append(headers)
        for obj in queryset.iterator():
            row = mapper(obj)
            # Prevent user-entered text from being interpreted as an Excel formula.
            row = [("'" + value) if isinstance(value, str) and value[:1] in "=+-@\t\r" else value for value in row]
            ws.append(row)
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="243B53")
            cell.alignment = Alignment(vertical="center")
        for col in ws.columns:
            values = list(col)
            width = min(max(max((len(str(c.value or "")) for c in values), default=10) + 2, 12), 42)
            ws.column_dimensions[get_column_letter(values[0].column)].width = width
        ws.row_dimensions[1].height = 24

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="komal-vilas-business-register.xlsx"'
    wb.save(response)
    return response
