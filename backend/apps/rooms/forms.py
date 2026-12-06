from django import forms
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone
from .models import Room
from apps.members.models import Member


class RoomForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ["room_number", "capacity", "is_active"]
        widgets = {
            "room_number": forms.TextInput(attrs={"class": "control"}),
            "capacity": forms.NumberInput(attrs={"class": "control", "min": 1}),
            "is_active": forms.CheckboxInput(),
        }

    def clean_capacity(self):
        value = self.cleaned_data["capacity"]
        if value < 1:
            raise forms.ValidationError("A room must have at least one bed.")
        return value

    def clean(self):
        cleaned = super().clean()
        floor = self.instance.floor if self.instance.pk else getattr(self, "floor", None)
        number = cleaned.get("room_number")
        if floor and number:
            qs = Room.objects.filter(floor=floor, room_number=number)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error("room_number", "This room number already exists on the floor.")
        return cleaned


class RoomPersonForm(forms.Form):
    existing_member = forms.ModelChoiceField(
        label="Existing tenant (optional)", queryset=Member.objects.all().order_by("full_name"),
        required=False, empty_label="Add a new tenant instead",
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    full_name = forms.CharField(
        label="New tenant name",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Enter full name",
            "autocomplete": "name",
            "autofocus": "autofocus",
        }),
    )
    phone_number = forms.CharField(
        label="Mobile number (optional)",
        max_length=15,
        required=False,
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

    def clean_phone_number(self):
        value = (self.cleaned_data.get("phone_number") or "").strip()
        if value.upper() in {"NA", "N/A", "-", "NONE"}:
            return ""
        return value

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("existing_member") and not (cleaned.get("full_name") or "").strip():
            self.add_error("full_name", "Enter a new tenant name or choose an existing tenant.")
        return cleaned
