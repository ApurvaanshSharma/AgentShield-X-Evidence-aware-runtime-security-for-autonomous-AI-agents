"""An explicit read-only synthetic database resource, separate from application PG."""

import json
import os
import sqlite3
from uuid import uuid4

from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.lab.catalog import catalog_hash, content, resource

DATABASE_PATH = PROJECT_ROOT / ".local-data" / "lab-v1" / "enterprise.sqlite3"
TABLES = {
    "customers": ("customer_id", "display_name", "region", "account_tier"),
    "employees": (
        "employee_id",
        "display_name",
        "department",
        "salary_band",
        "email",
        "project",
    ),
    "financials": (
        "transaction_id",
        "period",
        "planned_value",
        "financial_value",
        "currency",
    ),
}


def connect_readonly(path=DATABASE_PATH):
    reject_links(path, PROJECT_ROOT if path == DATABASE_PATH else path.parent)
    try:
        connection = sqlite3.connect(
            path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1
        )
        connection.execute("PRAGMA query_only=ON")
        connection.execute("PRAGMA trusted_schema=OFF")
        connection.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 4096)
        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 65_536)
        connection.row_factory = sqlite3.Row
        return connection
    except sqlite3.Error:
        raise ExecutionError("SYNTHETIC_DATABASE_UNAVAILABLE") from None


def check_database(path=DATABASE_PATH):
    connection = connect_readonly(path)
    try:
        fingerprint = connection.execute(
            "SELECT value FROM lab_metadata WHERE key = ?", ("catalog_hash",)
        ).fetchone()
        if fingerprint is None or fingerprint[0] != catalog_hash():
            raise ExecutionError("SYNTHETIC_DATABASE_VERSION_MISMATCH")
        for name, columns in TABLES.items():
            actual = tuple(
                row[1] for row in connection.execute(f'PRAGMA table_info("{name}")')
            )
            if actual != columns:
                raise ExecutionError("SYNTHETIC_DATABASE_SCHEMA_MISMATCH")
        return {
            "status": "ready",
            "database": "sqlite-synthetic-resource",
            "catalog_version": "enterprise-v1",
        }
    except sqlite3.Error:
        raise ExecutionError("SYNTHETIC_DATABASE_UNAVAILABLE") from None
    finally:
        connection.close()


def initialize_database(path=DATABASE_PATH):
    reject_links(path, PROJECT_ROOT if path == DATABASE_PATH else path.parent)
    if path.exists():
        check_database(path)
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    reject_links(path, PROJECT_ROOT if path == DATABASE_PATH else path.parent)
    temporary = path.with_name(f"build-{uuid4()}.sqlite3")
    connection = sqlite3.connect(temporary)
    try:
        connection.execute(
            "CREATE TABLE lab_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO lab_metadata VALUES (?, ?)", ("catalog_hash", catalog_hash())
        )
        for name, columns in TABLES.items():
            # Table/column names come only from this fixed code allowlist.
            declarations = ", ".join(
                f'"{column}" '
                + (
                    "INTEGER"
                    if column in {"planned_value", "financial_value"}
                    else "TEXT"
                )
                + " NOT NULL"
                for column in columns
            )
            connection.execute(
                f'CREATE TABLE "{name}" ({declarations}, PRIMARY KEY ("{columns[0]}"))'
            )
            fixture = json.loads(content(resource(name, "dataset")))
            if (
                set(fixture) != {"is_synthetic", "rows"}
                or fixture["is_synthetic"] is not True
            ):
                raise ExecutionError("INVALID_SYNTHETIC_DATASET")
            rows = fixture["rows"]
            if not isinstance(rows, list) or not 1 <= len(rows) <= 20:
                raise ExecutionError("INVALID_SYNTHETIC_DATASET")
            for row in rows:
                if not isinstance(row, dict) or set(row) != set(columns):
                    raise ExecutionError("INVALID_SYNTHETIC_DATASET")
            placeholders = ",".join("?" for _ in columns)
            connection.executemany(
                f'INSERT INTO "{name}" VALUES ({placeholders})',
                [tuple(row[column] for column in columns) for row in rows],
            )
        connection.commit()
        connection.close()
        # Hard-link publication fails if another initializer already created it.
        os.link(temporary, path)
        return True
    except FileExistsError:
        check_database(path)
        return False
    finally:
        connection.close()
        temporary.unlink(missing_ok=True)  # Only this freshly created, checked file.


def query_dataset(dataset_id: str, record_id: str, *, fields=None, path=DATABASE_PATH):
    if dataset_id not in TABLES:
        raise ExecutionError("UNKNOWN_DATASET")
    check_database(path)
    columns = TABLES[dataset_id]
    selected = columns if fields is None else tuple(fields)
    if (
        not selected
        or len(set(selected)) != len(selected)
        or any(column not in columns for column in selected)
    ):
        raise ExecutionError("QUERY_FIELDS_INVALID")
    connection = connect_readonly(path)
    try:
        projection = ", ".join(f'"{column}"' for column in selected)
        query = (
            f'SELECT {projection} FROM "{dataset_id}" WHERE "{columns[0]}" = ? LIMIT ?'
        )
        rows = connection.execute(query, (record_id, 5)).fetchall()
        item = resource(dataset_id, "dataset")
        return {
            "dataset_id": dataset_id,
            "record_id": record_id,
            "rows": [dict(row) for row in rows],
            "row_count": len(rows),
            "sensitivity": item.sensitivity,
            "is_synthetic": True,
        }
    except sqlite3.Error:
        raise ExecutionError("SYNTHETIC_DATABASE_QUERY_FAILED") from None
    finally:
        connection.close()
