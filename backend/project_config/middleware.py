from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse


class BusinessLoginRequiredMiddleware:
    """Require a signed-in staff user for business records and exports."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info
        public_paths = {reverse("login")}
        if path in public_paths or path.startswith("/static/") or path.startswith("/media/"):
            return self.get_response(request)
        if path.startswith("/admin/"):
            return self.get_response(request)
        if not request.user.is_authenticated:
            return redirect(f"{settings.LOGIN_URL}?next={request.get_full_path()}")
        return self.get_response(request)
