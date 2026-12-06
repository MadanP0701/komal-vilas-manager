from django import forms
from django.db import models
from django.db.models import Exists, OuterRef
from django.utils import timezone
from apps.rooms.models import Bed, RoomAllocation
from .models import Member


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

    def clean_phone_number(self):
        value = (self.cleaned_data.get("phone_number") or "").strip()
        value = "" if value.upper() in {"NA", "N/A", "-", "NONE"} else value
        if value:
            matches = Member.objects.filter(phone_number=value)
            if self.instance.pk:
                matches = matches.exclude(pk=self.instance.pk)
            if matches.exists():
                raise forms.ValidationError("This phone number is already attached to another tenant. Choose that tenant when assigning a room, or verify the number.")
        return value

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["phone_number"].required = False
        for name, field in self.fields.items():
            if name not in {"date_of_joining", "permanent_address", "notes", "is_active"}:
                field.widget.attrs["class"] = "form-control"


class RoomAllocationForm(forms.Form):
    existing_member = forms.ModelChoiceField(
        label="Existing tenant (optional)", queryset=Member.objects.all().order_by("full_name"),
        required=False, empty_label="Add a new tenant instead",
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    person_name = forms.CharField(
        label="New tenant name",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Type the person's full name",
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
        today = timezone.localdate()
        active_allocation = RoomAllocation.objects.filter(
            bed_id=OuterRef("pk"), date_from__lte=today
        ).filter(models.Q(date_to__isnull=True) | models.Q(date_to__gte=today))
        self.fields["bed"].queryset = Bed.objects.filter(
            is_active=True, room__is_active=True, room__floor__branch__is_active=True
        ).annotate(has_active_allocation=Exists(active_allocation)).filter(
            has_active_allocation=False
        ).select_related("room__floor__branch").order_by(
            "room__floor__branch__name",
            "room__floor__floor_number",
            "room__room_number",
            "id",
        )
        self.fields["bed"].label_from_instance = lambda bed: (
            f"{bed.room.floor.branch.name} · Floor {bed.room.floor.floor_number} · "
            f"Room {bed.room.room_number} · Bed {bed.bed_number}"
        )
        self.fields["existing_member"].label_from_instance = lambda member: (
            f"{member.full_name} · {member.phone_number or 'NA'} · #{member.pk}"
        )

    def clean_bed(self):
        bed = self.cleaned_data["bed"]
        joining = self.cleaned_data.get("date_from")
        if joining and RoomAllocation.objects.filter(
            bed=bed, date_from__lte=joining
        ).filter(models.Q(date_to__isnull=True) | models.Q(date_to__gte=joining)).exists():
            raise forms.ValidationError("This bed is already occupied on the selected joining date.")
        return bed

    def clean_phone_number(self):
        value = (self.cleaned_data.get("phone_number") or "").strip()
        if value.upper() in {"NA", "N/A", "-", "NONE"}:
            return ""
        return value

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("existing_member") and not (cleaned.get("person_name") or "").strip():
            self.add_error("person_name", "Enter a new tenant name or choose an existing tenant.")
        return cleaned
