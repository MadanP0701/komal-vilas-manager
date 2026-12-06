from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView
from .models import Member
from .forms import MemberForm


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
