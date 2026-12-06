KOMAL VILAS — CONNECTED PROPERTY HIERARCHY

This package replaces the earlier disconnected Branch/Floor/Room/Bed screens with a nested workflow:
Branch -> Floors -> Rooms -> Beds.

INSTALL
1. Extract this ZIP into the project ROOT (komal-vilas), merging folders.
2. It replaces files in backend/apps/branches and backend/apps/rooms.
3. Open backend/project_config/urls.py and ensure urlpatterns includes ALL these routes:
   path("branches/", include("apps.branches.urls")),
   path("rooms/", include("apps.rooms.urls")),
   Keep admin and analytics routes, plus any other existing routes (e.g. members).
   Do not replace the whole urls.py with this list if it has additional routes.
4. From backend folder:
   python manage.py check
   python manage.py runserver
5. Open http://127.0.0.1:8000/branches/

WORKFLOW
Add branch -> open branch -> add floor -> open floor -> add room -> open room -> add beds.

No migrations are included; this uses the existing Branch, Floor, Room and Bed models.
This package does not yet implement member-to-bed allocation or occupancy tracking.
