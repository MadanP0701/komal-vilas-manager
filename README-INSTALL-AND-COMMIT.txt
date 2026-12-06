KOMAL VILAS — COMBINED ROOM, BED & MEMBER MANAGEMENT PACKAGE

WHAT THIS ZIP INCLUDES
- Room list + add room
- Bed list + add bed
- Member list + add member
- Complete URL configuration for the existing dashboard, branches, rooms and members

INSTALL
1. Extract this ZIP into the project ROOT folder: komal-vilas.
2. Choose "Replace files in destination" if Windows asks.
   This package's urls.py preserves the existing dashboard and branches routes
   and adds rooms and members routes.
3. Confirm these folders now exist:
   backend/apps/rooms/
   backend/apps/members/
4. Open PowerShell in the backend folder and run:
   python manage.py check
5. If the check passes, run:
   python manage.py runserver

TEST URLS
- Dashboard: http://127.0.0.1:8000/
- Branches:  http://127.0.0.1:8000/branches/
- Rooms:     http://127.0.0.1:8000/rooms/
- Beds:      http://127.0.0.1:8000/rooms/beds/
- Members:   http://127.0.0.1:8000/members/

IMPORTANT
- This is a combined package for the Rooms, Beds and Members screens, not the
  entire finished Komal Vilas product.
- It assumes the existing Branches and Analytics apps/routes are already in
  your project, as installed earlier.
- It uses the existing database models and includes no new migrations.
- Add a room only after a Floor exists. Add a bed only after a Room exists.
- Member registration does not yet assign a bed or create a bill.

GIT COMMIT
After `python manage.py check` passes, go to the project ROOT folder
(the folder containing backend, .git and requirements.txt) and run:

git status
git add backend/apps/rooms backend/apps/members backend/project_config/urls.py
git commit -m "Add room, bed and member management"

Do not use `git add .` for this commit. It avoids accidentally staging .env,
the local database, or unrelated files.

If `git status` shows other modified files that belong to this work, review
them before staging. Never stage .env or db.sqlite3.
