"""Create a consistent backup of the Komal Vilas database.

PostgreSQL (default):  uses ``pg_dump`` -> backups/komal_vilas_<timestamp>.dump
SQLite (only when DJANGO_DB_ENGINE=sqlite): uses SQLite's online backup API.

Run from the ``backend`` folder:  py backup_database.py

Restore a PostgreSQL backup into an EMPTY database with:
    pg_restore --no-owner --dbname <database> --host <host> --username <user> <file>.dump
"""
from datetime import datetime
from pathlib import Path
import glob
import os
import shutil
import subprocess
import sys

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project_config.settings")
BACKUP_DIR = Path(os.environ.get("KV_BACKUP_DIR", str(BASE_DIR.parent / "backups"))).expanduser()


def find_postgres_tool(name):
    """Find pg_dump / pg_restore: PG_DUMP_PATH override, PATH, then Windows install folders."""
    override = os.environ.get("PG_DUMP_PATH")
    if override and name == "pg_dump":
        return override
    found = shutil.which(name)
    if found:
        return found
    if os.name == "nt":
        pattern = rf"C:\Program Files\PostgreSQL\*\bin\{name}.exe"
        candidates = glob.glob(pattern)

        def version_key(path):
            folder = Path(path).parent.parent.name
            return int(folder) if folder.isdigit() else -1

        if candidates:
            return max(candidates, key=version_key)  # newest install: pg_dump must be >= server version
    return None


def backup_postgres(db, stamp):
    pg_dump = find_postgres_tool("pg_dump")
    if not pg_dump:
        raise SystemExit(
            "pg_dump was not found. Install the PostgreSQL client tools, add PostgreSQL's bin folder "
            "to PATH, or set PG_DUMP_PATH to the full path of pg_dump."
        )
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    destination = BACKUP_DIR / f"komal_vilas_{stamp}.dump"
    command = [
        pg_dump, "--format=custom", "--no-owner", "--no-acl",
        "--host", str(db.get("HOST") or "localhost"),
        "--port", str(db.get("PORT") or "5432"),
        "--username", str(db["USER"]),
        "--dbname", str(db["NAME"]),
        "--file", str(destination),
    ]
    env = os.environ.copy()
    if db.get("PASSWORD"):
        env["PGPASSWORD"] = str(db["PASSWORD"])  # via environment, so it never appears in a command line
    sslmode = (db.get("OPTIONS") or {}).get("sslmode")
    if sslmode:
        env["PGSSLMODE"] = sslmode
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    if result.returncode != 0 or not destination.exists() or destination.stat().st_size == 0:
        destination.unlink(missing_ok=True)  # never leave a partial/empty file that looks like a backup
        raise SystemExit(f"pg_dump failed (exit {result.returncode}):\n{result.stderr.strip()}")

    pg_restore = find_postgres_tool("pg_restore")
    if not pg_restore:  # look next to the pg_dump we just used
        sibling = Path(pg_dump).with_name("pg_restore" + (".exe" if os.name == "nt" else ""))
        pg_restore = str(sibling) if sibling.exists() else None
    if pg_restore:
        check = subprocess.run([pg_restore, "--list", str(destination)], capture_output=True, text=True)
        if check.returncode != 0:
            destination.unlink(missing_ok=True)  # an unreadable backup must not sit there looking real
            raise SystemExit(f"Backup could not be read back and was discarded:\n{check.stderr.strip()}")
        print("Backup verified: archive is readable.")
    return destination


def backup_sqlite(db, stamp):
    import sqlite3

    source = Path(str(db["NAME"]))
    if not source.exists():
        raise SystemExit(f"Database not found: {source}")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    destination = BACKUP_DIR / f"komal_vilas_{stamp}.sqlite3"
    with sqlite3.connect(source) as source_db, sqlite3.connect(destination) as target:
        source_db.backup(target)
    return destination


def main():
    from django.conf import settings
    from django.core.exceptions import ImproperlyConfigured

    try:
        db = settings.DATABASES["default"]
    except ImproperlyConfigured as exc:
        raise SystemExit(str(exc))
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if db["ENGINE"].endswith("sqlite3"):
        destination = backup_sqlite(db, stamp)
    else:
        destination = backup_postgres(db, stamp)
    print(f"Backup created: {destination}")


if __name__ == "__main__":
    main()
