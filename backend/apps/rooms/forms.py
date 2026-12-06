from django import forms
from .models import Room


class RoomForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ["room_number", "capacity", "is_active"]
        widgets = {
            "room_number": forms.TextInput(attrs={"class": "control"}),
            "capacity": forms.NumberInput(attrs={"class": "control", "min": 1}),
            "is_active": forms.CheckboxInput(),
        }


class RoomPersonForm(forms.Form):
    full_name = forms.CharField(
        label="Person name",
        max_length=150,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Enter full name",
            "autocomplete": "name",
            "autofocus": "autofocus",
        }),
    )
    phone_number = forms.CharField(
        label="Mobile number",
        max_length=15,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Enter mobile number",
            "inputmode": "tel",
            "autocomplete": "tel",
        }),
    )
    date_of_joining = forms.DateField(
        label="Joining date",
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
    )
