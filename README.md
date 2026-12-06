# Komal Vilas Business Management

A Django-based property/PG management workspace with branches, rooms, members, billing, payments, expenses, reports and a database-backed digital register.

## Install / run on Windows

1. **Back up your existing project folder and `backend/db.sqlite3` first.** The upgrade ZIP intentionally does not include the database, so extracting it will not overwrite your business records.
2. Extract this ZIP into your existing project folder (the folder containing `backend/`) and allow files to merge/replace.
3. Open PowerShell in `backend/`. Create and activate a virtual environment if needed:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   py -m pip install -r ..\requirements.txt
   ```
4. Check the project and create the first manager account:
   ```powershell
   py manage.py check
   py manage.py migrate
   py manage.py createsuperuser
   py manage.py runserver
   ```
5. Open `http://127.0.0.1:8000/` and sign in with the superuser account.

## What changed

- **Digital Register:** searchable database views for members, payments, monthly bills, expenses and occupancy history. The page refreshes every 60 seconds and reflects records saved in the app.
- **Excel workbook:** use **Export all to Excel** to download a workbook with separate Members, Payments, Monthly bills, Expenses and Occupancy sheets. Filters, frozen headings and readable column widths are included.
- **Dashboard navigation:** Digital Register is available from the sidebar and overview. The unused “Settings — Soon” placeholder was removed.
- **Payment safety:** allocations are checked against bill balances before a payment is saved, avoiding a server error and partial records.
- **Authentication:** business pages and exports require a signed-in user. Create a superuser as shown above.
- **Query improvements:** bill lists and dues use aggregate queries rather than one extra database query per bill.

## Important operational notes

- The register is live against the app's database and auto-refreshes; Excel export is a point-in-time snapshot. It is **not** a shared Microsoft Excel Online workbook and edits made inside a downloaded `.xlsx` do not sync back into this app.
- Existing SQLite data is preserved by this upgrade package. Back up `backend/db.sqlite3` regularly. For multiple people using the app simultaneously over a network, move to PostgreSQL and deploy behind HTTPS before relying on it as a production system.
- Before public or internet deployment, set a long random `DJANGO_SECRET_KEY`, set `DJANGO_DEBUG=0`, and configure `DJANGO_ALLOWED_HOSTS`. The included default secret is development-only.
- This application is an operational register, not audited accounting or tax software. Verify financial totals against source receipts and bank records.

## Troubleshooting

- If Excel export says `openpyxl` is missing, run `py -m pip install openpyxl` in the active environment.
- If you cannot sign in, create/reset a staff account using `py manage.py createsuperuser` or `py manage.py changepassword <username>`.
- If a page is missing after extraction, confirm you merged the ZIP into the project root containing `backend/`, not inside `backend/` itself.

## December 2026 business workflow updates

- **Settings:** Open Settings in the sidebar to maintain the business name, contact details, address, invoice prefix and billing day.
- **Room pricing:** Settings → Manage room pricing. Select multiple rooms, enter one monthly amount and effective date, then apply. Each update is stored in room fee history; older pricing records remain available.
- **Automatic monthly billing:** Rent & Payments → Monthly bills → Generate from room pricing. Choose the billing month. Each active allocation is billed at the rent assigned to its room as of the first day of that month. Existing bills are left unchanged; allocations without an applicable room rent are skipped.
- **Unified dashboard:** The dashboard combines the operational and financial overview. The old Overview URL redirects to it.
- **Excel Centre:** The central workbook export includes members, payments, monthly bills, expenses, occupancy, room pricing history and branch/room details.
- **Reusable selections:** Existing branches and expense categories remain shared database selections in their respective forms, rather than requiring duplicate text entry.

Run database migrations after updating: `python manage.py migrate` from the `backend` directory.
