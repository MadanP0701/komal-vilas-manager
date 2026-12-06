from django import forms
from .models import Branch, Floor

class BranchForm(forms.ModelForm):
    class Meta:
        model = Branch
        fields = ["name", "address", "is_active"]

class FloorForm(forms.ModelForm):
    class Meta:
        model = Floor
        fields = ["branch", "floor_number", "name"]
