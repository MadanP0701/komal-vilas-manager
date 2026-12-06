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
