KOMAL VILAS — ROOM & BED MANAGEMENT

1. Extract this ZIP into the project ROOT folder: komal-vilas
   Allow folders/files to merge. These files go inside backend/apps/rooms/.

2. Open backend/project_config/urls.py and add this line to urlpatterns:
   path("rooms/", include("apps.rooms.urls")),

   The file should still include admin, analytics and branches routes.
   Do not remove existing routes.

3. Open PowerShell in the backend folder and run:
   python manage.py check

4. If no errors, run:
   python manage.py runserver

5. Open:
   http://127.0.0.1:8000/rooms/
   http://127.0.0.1:8000/rooms/beds/

This uses the existing Room, Bed and Floor models. It does not require new migrations.
Room creation requires an existing Floor. Bed creation requires an existing Room.
