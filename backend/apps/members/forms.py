from django import forms
from apps.rooms.models import Bed, RoomAllocation


class MemberForm(forms.ModelForm):
    class Meta:
        from .models import Member
        model = Member
        fields = [
            "full_name", "phone_number", "alternate_phone", "email",
            "gender", "permanent_address", "guardian_name", "guardian_phone",
            "date_of_joining", "is_active", "notes",
        ]
        widgets = {
            "date_of_joining": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "permanent_address": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name not in {"date_of_joining", "permanent_address", "notes", "is_active"}:
                field.widget.attrs["class"] = "form-control"


class RoomAllocationForm(forms.Form):
    person_name = forms.CharField(
        label="Person name",
        max_length=150,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Type the person's full name",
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
        }),
    )
    bed = forms.ModelChoiceField(
        label="Room",
        queryset=Bed.objects.none(),
        widget=forms.Select(attrs={"class": "form-control"}),
        empty_label="Choose an available room",
    )
    date_from = forms.DateField(
        label="Joining date",
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["bed"].queryset = Bed.objects.filter(
            is_active=True
        ).exclude(allocations__date_to__isnull=True).select_related("room__floor__branch").order_by(
            "room__floor__branch__name",
            "room__floor__floor_number",
            "room__room_number",
            "id",
        )
        self.fields["bed"].label_from_instance = lambda bed: (
            f"{bed.room.floor.branch.name} · Floor {bed.room.floor.floor_number} · "
            f"Room {bed.room.room_number}"
        )

    def clean_bed(self):
        bed = self.cleaned_data["bed"]
        if RoomAllocation.objects.filter(bed=bed, date_to__isnull=True).exists():
            raise forms.ValidationError("This room is already full at that place. Choose another room.")
        return bed
