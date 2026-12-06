KOMAL VILAS — MEMBER TO BED ALLOCATION

Extract this ZIP into the project ROOT (komal-vilas), merging/replacing files.

This package updates:
- backend/apps/members/forms.py
- backend/apps/members/views.py
- backend/apps/members/urls.py
- adds two allocation templates

It assumes the existing Member model and the verified RoomAllocation model:
member, bed, date_from, date_to.

Test from backend:
  python manage.py check
  python manage.py runserver

Open:
  http://127.0.0.1:8000/members/allocations/

Workflow:
1. Create members.
2. Create branch -> floor -> room -> beds.
3. Assign a member to an active bed.
4. End an allocation when the member leaves.

This does not yet implement mid-month billing, transfers, or automatic occupancy dashboard calculations.
No migrations are included.
