from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView
from django.shortcuts import redirect, render
from django.contrib import messages
from .models import Member
from apps.rooms.models import RoomAllocation
from .forms import MemberForm, RoomAllocationForm


class MemberListView(ListView):
    model = Member
    template_name = "members/member_list.html"
    context_object_name = "members"
    ordering = ["full_name"]


class MemberCreateView(CreateView):
    model = Member
    form_class = MemberForm
    template_name = "members/form.html"
    success_url = reverse_lazy("members:member_list")
    extra_context = {"page_title": "Add member"}


class AllocationListView(ListView):
    model = RoomAllocation
    template_name = "members/allocation_list.html"
    context_object_name = "allocations"
    queryset = RoomAllocation.objects.select_related(
        "member", "bed__room__floor__branch"
    ).order_by("-date_from")


def allocation_add(request):
    form = RoomAllocationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        allocation = form.save()
        messages.success(request, f"Bed {allocation.bed.bed_number} assigned to {allocation.member.full_name}.")
        return redirect("members:allocation_list")
    return render(request, "members/allocation_form.html", {"form": form})


def allocation_end(request, pk):
    from django.shortcuts import get_object_or_404
    from django.utils import timezone
    allocation = get_object_or_404(RoomAllocation, pk=pk, date_to__isnull=True)
    if request.method == "POST":
        allocation.date_to = timezone.localdate()
        allocation.save(update_fields=["date_to"])
        messages.success(request, "Bed allocation ended.")
    return redirect("members:allocation_list")
