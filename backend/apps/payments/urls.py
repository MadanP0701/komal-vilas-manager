from django.urls import path
from . import views

app_name = "payments"

urlpatterns = [
    path("", views.bill_list, name="bill_list"),
    path("bills/add/", views.bill_create, name="bill_create"),
    path("bills/<int:bill_id>/mark-paid/", views.quick_mark_paid, name="quick_mark_paid"),
    path("bills/generate/", views.generate_monthly_bills, name="generate_monthly_bills"),
    path("payments/", views.payment_list, name="payment_list"),
    path("payments/add/", views.payment_create, name="payment_create"),
    path("members/<int:member_id>/dues/", views.member_dues, name="member_dues"),
]