from django import forms
from .models import Room, Bed


class RoomForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ["floor", "room_number", "capacity", "is_active"]
        widgets = {
            "floor": forms.Select(attrs={"class": "form-control"}),
            "room_number": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. 101"}),
            "capacity": forms.NumberInput(attrs={"class": "form-control", "min": "1"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check"}),
        }


class BedForm(forms.ModelForm):
    class Meta:
        model = Bed
        fields = ["room", "bed_number", "is_active"]
        widgets = {
            "room": forms.Select(attrs={"class": "form-control"}),
            "bed_number": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. A"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check"}),
        }
