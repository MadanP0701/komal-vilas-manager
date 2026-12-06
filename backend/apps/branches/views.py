from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView
from .forms import BranchForm, FloorForm
from .models import Branch, Floor

class BranchListView(ListView):
    model = Branch
    template_name = "branches/branch_list.html"
    context_object_name = "branches"
    ordering = ["name"]

class BranchCreateView(CreateView):
    form_class = BranchForm
    template_name = "branches/form.html"
    success_url = reverse_lazy("branches:branch_list")
    extra_context = {"page_title": "Add a branch"}

class FloorListView(ListView):
    model = Floor
    template_name = "branches/floor_list.html"
    context_object_name = "floors"
    ordering = ["branch__name", "floor_number"]

class FloorCreateView(CreateView):
    form_class = FloorForm
    template_name = "branches/form.html"
    success_url = reverse_lazy("branches:floor_list")
    extra_context = {"page_title": "Add a floor"}
