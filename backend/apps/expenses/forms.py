from django import forms
from .models import Expense, ExpenseCategory

class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["expense_type", "branch", "category", "amount", "expense_date", "description", "payment_method"]
        widgets = {
            "expense_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = ExpenseCategory.objects.filter(is_active=True).order_by("name")
        self.fields["branch"].queryset = self.fields["branch"].queryset.filter(is_active=True).order_by("name")

    def clean(self):
        cleaned = super().clean()
        kind, branch = cleaned.get("expense_type"), cleaned.get("branch")
        if kind == "branch" and not branch:
            self.add_error("branch", "Select the branch for this expense.")
        if kind == "shared" and branch:
            self.add_error("branch", "Shared expenses are recorded centrally; leave branch blank.")
        amount = cleaned.get("amount")
        if amount is not None and amount <= 0:
            self.add_error("amount", "Expense amount must be greater than zero.")
        return cleaned

class ExpenseCategoryForm(forms.ModelForm):
    class Meta:
        model = ExpenseCategory
        fields = ["name", "description", "is_active"]
