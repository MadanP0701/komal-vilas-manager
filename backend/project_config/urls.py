from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.analytics.urls")),
    path("branches/", include("apps.branches.urls")),
    path("rooms/", include("apps.rooms.urls")),
    path("members/", include("apps.members.urls")),
    path("payments/", include("apps.payments.urls")),
    path("expenses/", include("apps.expenses.urls")),
]
