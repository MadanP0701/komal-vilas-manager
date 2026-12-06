
from django import forms
from .models import MonthlyBill, Payment, PaymentAllocation


class MonthlyBillForm(forms.ModelForm):
    class Meta:
        model = MonthlyBill
        fields = ["member", "billing_month", "amount_due"]
        widgets = {
            "billing_month": forms.DateInput(attrs={"type": "date"})
        }


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = [
            "amount",
            "payment_method",
            "transaction_reference",
            "payment_date",
            "notes",
        ]
        widgets = {
            "payment_date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }


class BillAllocationForm(forms.Form):
    bill = forms.ModelChoiceField(
        queryset=MonthlyBill.objects.none(),
        widget=forms.HiddenInput()
    )
    amount = forms.DecimalField(
        min_value=0.01,
        max_digits=10,
        decimal_places=2,
        required=False
    )

    def __init__(self, *args, member=None, **kwargs):
        super().__init__(*args, **kwargs)
        if member is not None:
            self.fields["bill"].queryset = MonthlyBill.objects.filter(
                member=member
            ).order_by("billing_month")
