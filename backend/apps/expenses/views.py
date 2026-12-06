from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import redirect, render
from .forms import ExpenseForm, ExpenseCategoryForm
from .models import Expense, ExpenseCategory

def expense_list(request):
    expenses = Expense.objects.select_related("branch", "category").order_by("-expense_date", "-created_at")
    selected_type = request.GET.get("type", "")
    if selected_type in ("branch", "shared"):
        expenses = expenses.filter(expense_type=selected_type)
    all_total = Expense.objects.aggregate(total=Sum("amount"))["total"] or 0
    branch_total = Expense.objects.filter(expense_type="branch").aggregate(total=Sum("amount"))["total"] or 0
    shared_total = Expense.objects.filter(expense_type="shared").aggregate(total=Sum("amount"))["total"] or 0
    return render(request, "expenses/expense_list.html", {
        "expenses": expenses, "selected_type": selected_type,
        "all_total": all_total, "branch_total": branch_total, "shared_total": shared_total,
    })

def expense_create(request):
    form = ExpenseForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Expense recorded.")
        return redirect("expenses:expense_list")
    return render(request, "expenses/form.html", {
        "form": form, "page_title": "Record an expense", "submit_label": "Save expense",
    })

def category_list(request):
    return render(request, "expenses/category_list.html", {
        "categories": ExpenseCategory.objects.order_by("name")
    })

def category_create(request):
    form = ExpenseCategoryForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Expense category created.")
        return redirect("expenses:category_list")
    return render(request, "expenses/form.html", {
        "form": form, "page_title": "Add expense category", "submit_label": "Save category",
    })
