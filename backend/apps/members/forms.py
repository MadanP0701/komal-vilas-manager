from django import forms
from .models import Member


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
