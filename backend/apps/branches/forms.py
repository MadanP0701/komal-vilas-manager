from django import forms
from .models import Branch, Floor

class BranchForm(forms.ModelForm):
    class Meta:
        model = Branch
        fields = ["name", "address", "is_active"]
        widgets = {"name": forms.TextInput(attrs={"class":"control"}),
                   "address": forms.Textarea(attrs={"class":"control","rows":2}),
                   "is_active": forms.CheckboxInput()}

class FloorForm(forms.ModelForm):
    class Meta:
        model = Floor
        fields = ["floor_number", "name"]
        widgets = {"floor_number": forms.NumberInput(attrs={"class":"control","min":0}),
                   "name": forms.TextInput(attrs={"class":"control","placeholder":"e.g. Ground floor"})}

    def clean(self):
        cleaned = super().clean()
        branch = self.instance.branch if self.instance.pk else getattr(self, "branch", None)
        number = cleaned.get("floor_number")
        if branch and number:
            qs = Floor.objects.filter(branch=branch, floor_number=number)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error("floor_number", "This floor number already exists in the branch.")
        return cleaned
