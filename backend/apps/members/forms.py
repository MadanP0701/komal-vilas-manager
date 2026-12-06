from django import forms
from .models import Member
from apps.rooms.models import RoomAllocation, Bed


class MemberForm(forms.ModelForm):
    class Meta:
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


class RoomAllocationForm(forms.ModelForm):
    class Meta:
        model = RoomAllocation
        fields = ["member", "bed", "date_from"]
        labels = {"member": "Person name", "bed": "Room / available place"}
        widgets = {
            "member": forms.Select(attrs={"class": "form-control"}),
            "bed": forms.Select(attrs={"class": "form-control"}),
            "date_from": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["member"].queryset = Member.objects.filter(
            is_active=True
        ).order_by("full_name")
        self.fields["bed"].queryset = Bed.objects.filter(
            is_active=True
        ).select_related("room__floor__branch").order_by(
            "room__floor__branch__name",
            "room__floor__floor_number",
            "room__room_number",
            "id",
        )
        self.fields["bed"].label_from_instance = lambda bed: (
            f"{bed.room.floor.branch.name} · "
            f"Floor {bed.room.floor.floor_number} · "
            f"Room {bed.room.room_number} · Available place"
        )

    def clean_bed(self):
        bed = self.cleaned_data["bed"]
        if bed.allocations.filter(date_to__isnull=True).exists():
            raise forms.ValidationError("This room place is already occupied.")
        return bed
