
from django import forms
from .models import MonthlyBill, Payment, PaymentAllocation


class MonthlyBillForm(forms.ModelForm):
    class Meta:
        model = MonthlyBill
        fields = ["member", "billing_month", "amount_due"]
        widgets = {
            "billing_month": forms.DateInput(attrs={"type": "date"})
        }

    def clean_amount_due(self):
        amount = self.cleaned_data["amount_due"]
        if amount <= 0:
            raise forms.ValidationError("Bill amount must be greater than zero.")
        return amount

    def clean(self):
        cleaned = super().clean()
        member, month = cleaned.get("member"), cleaned.get("billing_month")
        if member and month:
            month = month.replace(day=1)
            qs = MonthlyBill.objects.filter(member=member, billing_month=month)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error("billing_month", "A bill already exists for this tenant and month.")
            cleaned["billing_month"] = month
        return cleaned


class PaymentForm(forms.ModelForm):
    payment_date = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )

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
            "payment_date": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount <= 0:
            raise forms.ValidationError("Payment must be greater than zero.")
        return amount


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
