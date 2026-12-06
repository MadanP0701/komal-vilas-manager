KOMAL VILAS DASHBOARD STARTER

1. Extract this ZIP into your existing project ROOT folder:
   C:\Users\madha\OneDrive\Desktop\Komal Vilas PG App\komal-vilas

   Extract beside the backend folder, NOT inside backend.

2. Merge the extracted backend folder with your existing backend folder.
   These files should be added:
   backend/apps/analytics/views.py
   backend/apps/analytics/urls.py
   backend/apps/analytics/templates/analytics/dashboard.html
   backend/apps/analytics/static/analytics/dashboard.css

3. Open backend/project_config/urls.py.
   Change:
       from django.urls import path
   to:
       from django.urls import include, path

   Then add this route inside urlpatterns (keep the existing admin route):
       path("", include("apps.analytics.urls")),

4. Open PowerShell in the backend folder, activate your existing environment:
       ..\.venv\Scripts\Activate.ps1

   Then run:
       python manage.py check
       python manage.py runserver

5. Open:
       http://127.0.0.1:8000/

NOTE:
- This is the first visual dashboard draft. The numbers are sample data.
- The navigation and filters are not connected yet.
- The actual Komal Vilas logo will replace the temporary KV monogram when we add the logo asset.
