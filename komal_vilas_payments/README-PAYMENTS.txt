KOMAL VILAS - PAYMENTS MODULE

1. Extract this ZIP into the project root (komal-vilas), preserving folders.
2. Ensure backend/project_config/urls.py includes:
   path("payments/", include("apps.payments.urls")),
   and has: from django.urls import include, path
3. Ensure django.contrib.messages is installed and its context processor and MessageMiddleware are enabled (Django defaults normally include them).
4. Run from backend:
   python manage.py check
   python manage.py runserver

Pages:
- /payments/             Monthly bills
- /payments/bills/add/   Create a monthly bill
- /payments/payments/    Payments received
- /payments/payments/add/ Record payment
- /payments/members/<id>/dues/ Member monthly dues

No model changes or migrations are included.

IMPORTANT:
This package uses the model fields described in the project build so far. Test with demo records first. If your PaymentAllocation.bill field has a custom related_name, update the paymentallocation references in views.py accordingly.
