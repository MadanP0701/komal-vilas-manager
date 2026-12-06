# Komal Vilas PG Management

Django-based PG operations app for branches, floors, rooms, tenants, occupancy, rent, payments, expenses, reports and the Excel Centre.

## Install / update on Windows

1. Close the running Django server.
2. Back up your existing project folder and database. Running `py backup_database.py` from `backend/` creates a consistent backup of whichever database is configured (PostgreSQL via `pg_dump`, or the old SQLite file) in `backups/`, outside `backend/`.
3. Extract this ZIP directly into your existing `komal-vilas` project root — the folder that already contains `backend/`. Merge folders and replace code files when prompted. **This ZIP intentionally excludes `backend/db.sqlite3`, `.env`, `.venv` and `.git`.**
4. Open PowerShell in `backend/`, activate your existing virtual environment, then run:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   py manage.py check
   py manage.py migrate
   py manage.py test
   py manage.py runserver
   ```

5. Open `http://127.0.0.1:8000/` and sign in.

The app uses **PostgreSQL**. If you are still on the old local SQLite database, follow [Moving from SQLite to PostgreSQL](#moving-from-sqlite-to-postgresql) first.

If this is a fresh installation, create the manager account once with `py manage.py createsuperuser` before running the server.

## Moving from SQLite to PostgreSQL

A one-time move that copies every record from the old `backend/db.sqlite3` into PostgreSQL. The SQLite file is only ever read, never changed, so you can always go back.

**1. Install PostgreSQL** (version 14 or newer) and make sure the server is running.

**2. Create an empty, UTF-8 database and a user** (in pgAdmin's Query Tool, or `psql` as the `postgres` user):

```sql
CREATE USER komal_vilas WITH PASSWORD 'choose-a-strong-password' CREATEDB;
CREATE DATABASE komal_vilas OWNER komal_vilas ENCODING 'UTF8' TEMPLATE template0;
```

`CREATEDB` lets `py manage.py test` create its temporary test database. Use a fresh, empty database: the transfer refuses to run if the target already holds records.

**3. Configure the connection.** Copy `.env.example` to `.env` (in the folder that contains `backend/`) and fill in the `POSTGRES_*` values. If `.env` already exists, just add them. Without them the app refuses to start rather than silently using the old SQLite file.

**4. Back up the SQLite file** (copy `backend/db.sqlite3` somewhere safe), then in PowerShell from `backend/`:

```powershell
.\.venv\Scripts\Activate.ps1
py -m pip install -r ..\requirements.txt
py manage.py check
py manage.py migrate
py migrate_sqlite_to_postgres.py
```

`migrate` creates the empty tables; `migrate_sqlite_to_postgres.py` copies the data in a single transaction and compares every table row-by-row before saving. It prints a table of counts and ends with `SUCCESS`. If it prints `STOPPED`, nothing was written to PostgreSQL; read the message, fix it, and run it again.

**5. Start the app:** `py manage.py runserver`, then sign in again (login sessions are not copied). Check a few records and the Payment Tracking page.

**Going back:** set `DJANGO_DB_ENGINE=sqlite` (in `.env`, or `$env:DJANGO_DB_ENGINE="sqlite"` for one PowerShell session) and the app uses your untouched SQLite file again. Anything entered after the move lives only in PostgreSQL.

## Rent and billing rules

- Rent is charged **per tenant**, not divided among people sharing a room. If Room 101 is ₹6,000/month, each tenant assigned to it receives a ₹6,000 bill for that month.
- Assigning a tenant to a room automatically creates their current-month bill when the room has an applicable rent record and the joining date has arrived.
- Opening Payment Tracking also fills missing bills for the selected month. The bulk generator remains available for backfilling or checking older months; it will not create duplicate bills.
- Each tenant can have only one monthly bill per billing month. A bill stores a room snapshot so moving later does not rewrite historical branch/floor attribution.
- Rent history is unique per room/effective date. If older records contain duplicate rent entries for the same date, the migration keeps the latest entry (the uploaded database duplicates checked during this update had matching rent values). Legacy duplicate tenant-month bills are consolidated, payment allocations are retained, and the highest original bill amount is kept.
- Bills already issued are not silently changed when room rent changes. A new rent effective date applies to bills that have not yet been created for the relevant month.
- This version bills the full monthly rent; it does not prorate partial months.

## Payments

- The PAID shortcut is available on the room page, Members list, Payment Tracking, Excel Centre → Monthly Bills, and a tenant's dues page.
- PAID records a real payment and allocation for the remaining balance. It does not merely change a status label. Repeated clicks after settlement do not create another payment.
- The shortcut records the method as **Not specified** because a one-click action cannot know whether the tenant paid by cash, UPI or bank. Use Record Payment when you need to record the actual method/reference or allocate a partial payment.
- Partial payments remain supported. Allocations cannot exceed a bill's outstanding balance.

## Tenant details

Phone numbers are optional. `NA`, `N/A` and `-` are normalized to blank, displayed as `NA`, and are not used to identify or merge tenants. If a phone number is supplied, it can be used to find an existing tenant during room assignment.

## Excel Centre and exports

The Excel Centre is a live, searchable view of the app's database. The Excel export is a point-in-time workbook; editing the downloaded workbook does not sync changes back into the app.

## Data and production readiness

- Data lives in PostgreSQL, which handles several people using the app at once. It is not automatically backed up: run `py backup_database.py` regularly (it needs PostgreSQL's `pg_dump`, found automatically on a standard Windows install) and keep backups on a separate drive or secure cloud location. Test a restore at least once: `pg_restore --no-owner --dbname <database> --host <host> --username <user> <backup>.dump` into an empty database.
- `py manage.py test` needs a database user with permission to create databases (`CREATEDB`, see above).
- Before internet deployment, configure a unique secret key, `DJANGO_DEBUG=0`, correct `DJANGO_ALLOWED_HOSTS`, HTTPS, staff permissions and automated backups.
- This is an operational PG management tool, not audited accounting or tax software. Reconcile payment and expense totals against receipts and bank/UPI statements.

## Troubleshooting

- Run `py manage.py check` after merging code.
- `Missing PostgreSQL setting(s)` means `.env` is missing or incomplete (see step 3 above). `password authentication failed` means the user/password in `.env` do not match the PostgreSQL user; `connection refused` means the PostgreSQL service is not running or `POSTGRES_HOST`/`POSTGRES_PORT` are wrong.
- Run `py manage.py migrate` after every update that includes migrations.
- If Excel export reports missing `openpyxl`, run `py -m pip install openpyxl` in the active virtual environment.
- If you cannot sign in, use `py manage.py createsuperuser` or `py manage.py changepassword <username>`.
