from django import forms
from .models import Room, Bed

class RoomForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ["room_number", "capacity", "is_active"]
        widgets = {"room_number": forms.TextInput(attrs={"class":"control"}),
                   "capacity": forms.NumberInput(attrs={"class":"control","min":1}),
                   "is_active": forms.CheckboxInput()}

class BedForm(forms.ModelForm):
    class Meta:
        model = Bed
        fields = ["bed_number", "is_active"]
        widgets = {"bed_number": forms.TextInput(attrs={"class":"control"}),
                   "is_active": forms.CheckboxInput()}
