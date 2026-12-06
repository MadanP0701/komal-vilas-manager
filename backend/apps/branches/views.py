from django.shortcuts import get_object_or_404, redirect, render
from .models import Branch, Floor
from .forms import BranchForm, FloorForm

def branch_list(request):
    return render(request, "branches/branch_list.html", {"branches": Branch.objects.all().order_by("name")})

def branch_add(request):
    form = BranchForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        branch = form.save()
        return redirect("branches:branch_detail", pk=branch.pk)
    return render(request, "branches/form.html", {"form": form, "title": "Add branch"})

def branch_detail(request, pk):
    branch = get_object_or_404(Branch, pk=pk)
    floors = branch.floors.all().order_by("floor_number")
    return render(request, "branches/branch_detail.html", {"branch": branch, "floors": floors})

def floor_add(request, branch_pk):
    branch = get_object_or_404(Branch, pk=branch_pk)
    form = FloorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        floor = form.save(commit=False)
        floor.branch = branch
        floor.save()
        return redirect("branches:floor_detail", pk=floor.pk)
    return render(request, "branches/form.html", {"form": form, "title": f"Add floor · {branch.name}"})

def floor_detail(request, pk):
    floor = get_object_or_404(Floor.objects.select_related("branch"), pk=pk)
    rooms = floor.rooms.all().order_by("room_number")
    return render(request, "branches/floor_detail.html", {"floor": floor, "rooms": rooms})
