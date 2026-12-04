"""
One-Time Migration Utility: SQL Server (SSMS) -> PostgreSQL
Transfers Users, AdminLogs, BARCODES, REGDATA, COPY_CODING,
BARCODE_CORRECTION_LOG, and BARCODE_LOCKS in fast 50,000-row COPY chunks
while preserving IDs and resetting PostgreSQL identity sequences.
"""
import argparse
import csv
import io
import os
import sys
from pathlib import Path

import psycopg2
import pyodbc
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


TABLE_SPECS = [
    {
        "pg_table": "users",
        "mssql_table": "[dbo].[Users]",
        "pk": "userid",
        "has_seq": False,
        "columns": [
            ("UserId", "userid"),
            ("FullName", "fullname"),
            ("UserName", "username"),
            ("Password", "password"),
            ("Status", "status"),
        ],
    },
    {
        "pg_table": "adminlogs",
        "mssql_table": "[dbo].[AdminLogs]",
        "pk": "id",
        "has_seq": True,
        "columns": [
            ("Id", "id"),
            ("AdminUserId", "adminuserid"),
            ("AdminUserName", "adminusername"),
            ("StudentId", "studentid"),
            ("StudentName", "studentname"),
            ("FieldName", "fieldname"),
            ("OldValue", "oldvalue"),
            ("NewValue", "newvalue"),
            ("Remarks", "remarks"),
            ("UpdatedAt", "updatedat"),
        ],
    },
    {
        "pg_table": "barcodes",
        "mssql_table": "[dbo].[BARCODES]",
        "pk": "id",
        "has_seq": True,
        "columns": [
            ("ID", "id"),
            ("COURSE", "course"),
            ("FOLDER", "folder"),
            ("IMG", "img"),
            ("IMG_PATH", "img_path"),
            ("BARCODE", "barcode"),
            ("COPY_CODE", "copy_code"),
            ("PAPER_CODE", "paper_code"),
            ("ROLLNO", "rollno"),
            ("CRBY", "crby"),
            ("CRAT", "crat"),
            ("REG", "reg"),
            ("ERR", "err"),
            ("CHK", "chk"),
            ("EXAM", "exam"),
            ("ER1", "er1"),
            ("ER2", "er2"),
        ],
    },
    {
        "pg_table": "copy_coding",
        "mssql_table": "[dbo].[COPY_CODING]",
        "pk": "id",
        "has_seq": True,
        "columns": [
            ("ID", "id"),
            ("PAPER_CODE", "paper_code"),
            ("BARCODE", "barcode"),
            ("BCODE", "bcode"),
            ("ROLLNO", "rollno"),
            ("OMR_NO", "omr_no"),
            ("OMR_SR", "omr_sr"),
            ("CRAT", "crat"),
            ("CRBY", "crby"),
            ("adm_session", "adm_session"),
            ("CD_TYPE", "cd_type"),
        ],
    },
    {
        "pg_table": "regdata",
        "mssql_table": "[dbo].[REGDATA]",
        "pk": "id",
        "has_seq": True,
        "columns": [
            ("ID", "id"),
            ("COLLEGE_ID", "college_id"),
            ("SEMESTER", "semester"),
            ("CENTER_ID", "center_id"),
            ("CENTER_NAME", "center_name"),
            ("COURSE_ID", "course_id"),
            ("ENROLL_NO", "enroll_no"),
            ("ROLLNO", "rollno"),
            ("NAME", "name"),
            ("SUB_TYPE", "sub_type"),
            ("SUB_CODE", "sub_code"),
            ("SUB_NAME", "sub_name"),
            ("PCODE", "pcode"),
            ("PAPER_CODE", "paper_code"),
            ("MM", "mm"),
            ("PM", "pm"),
            ("BARCODE", "barcode"),
            ("OMR_NO", "omr_no"),
            ("OMR_SR", "omr_sr"),
            ("MARKS", "marks"),
            ("STATUS", "status"),
            ("TRANSFER", "transfer"),
            ("CHECKED", "checked"),
            ("MARKS2", "marks2"),
        ],
    },
    {
        "pg_table": "barcode_correction_log",
        "mssql_table": "[dbo].[BARCODE_CORRECTION_LOG]",
        "pk": "id",
        "has_seq": True,
        "columns": [
            ("ID", "id"),
            ("BARCODE_ID", "barcode_id"),
            ("BARCODE", "barcode"),
            ("FIELD_NAME", "field_name"),
            ("OLD_VALUE", "old_value"),
            ("NEW_VALUE", "new_value"),
            ("CORRECTED_BY", "corrected_by"),
            ("CORRECTED_AT", "corrected_at"),
            ("REMARKS", "remarks"),
        ],
    },
    {
        "pg_table": "barcode_locks",
        "mssql_table": "[dbo].[BARCODE_LOCKS]",
        "pk": "barcode_id",
        "has_seq": False,
        "columns": [
            ("BARCODE_ID", "barcode_id"),
            ("LOCKED_BY", "locked_by"),
            ("LOCKED_AT", "locked_at"),
            ("EXPIRES_AT", "expires_at"),
        ],
    },
]

NULL_SENTINEL = r"\N"


def ensure_postgres_database(host: str, port: int, user: str, password: str, dbname: str) -> None:
    conn = psycopg2.connect(host=host, port=port, user=user, password=password, dbname="postgres")
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (dbname,))
    exists = cur.fetchone()
    if not exists:
        print(f"Creating PostgreSQL database '{dbname}'...")
        cur.execute(f'CREATE DATABASE "{dbname}";')
    cur.close()
    conn.close()


def apply_schema(pg_conn) -> None:
    schema_file = BASE_DIR / "migrations" / "001_postgres_schema.sql"
    sql_text = schema_file.read_text(encoding="utf-8")
    with pg_conn.cursor() as cur:
        cur.execute(sql_text)
    pg_conn.commit()
    print("Applied PostgreSQL schema 001_postgres_schema.sql.")


def mssql_table_exists(ms_cur, mssql_table: str) -> bool:
    clean_name = mssql_table.replace("[dbo].", "").strip("[]")
    ms_cur.execute(
        "SELECT 1 FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = ?",
        (clean_name,),
    )
    return ms_cur.fetchone() is not None


def format_csv_cell(val):
    if val is None:
        return NULL_SENTINEL
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, str):
        return val.replace("\x00", "")
    return str(val)


def migrate_table(ms_conn, pg_conn, spec: dict, batch_size: int = 50000, truncate: bool = False) -> None:
    ms_cur = ms_conn.cursor()
    pg_cur = pg_conn.cursor()

    if not mssql_table_exists(ms_cur, spec["mssql_table"]):
        print(f"[SKIP] SQL Server table {spec['mssql_table']} does not exist.")
        return

    pg_table = spec["pg_table"]
    if truncate:
        pg_cur.execute(f"TRUNCATE TABLE {pg_table} RESTART IDENTITY CASCADE;")
        pg_conn.commit()
    else:
        pg_cur.execute(f"SELECT COUNT(*) FROM {pg_table};")
        existing_cnt = pg_cur.fetchone()[0]
        if existing_cnt > 0:
            print(f"[SKIP] PostgreSQL table '{pg_table}' already has {existing_cnt:,} rows (use --truncate to reload).")
            return

    ms_cols = ", ".join(f"[{c[0]}]" for c in spec["columns"])
    pg_cols = ", ".join(c[1] for c in spec["columns"])
    order_col = spec["columns"][0][0]

    print(f"Migrating {spec['mssql_table']} -> {pg_table}...")
    ms_cur.execute(f"SELECT {ms_cols} FROM {spec['mssql_table']} WITH (NOLOCK) ORDER BY [{order_col}] ASC")

    total_copied = 0
    while True:
        rows = ms_cur.fetchmany(batch_size)
        if not rows:
            break

        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        for row in rows:
            writer.writerow([format_csv_cell(v) for v in row])

        buf.seek(0)
        copy_sql = (
            f"COPY {pg_table} ({pg_cols}) FROM STDIN "
            f"WITH (FORMAT csv, NULL '{NULL_SENTINEL}')"
        )
        pg_cur.copy_expert(copy_sql, buf)
        pg_conn.commit()
        total_copied += len(rows)
        print(f"  -> {pg_table}: {total_copied:,} rows migrated...")

    if spec["has_seq"] and total_copied > 0:
        pk = spec["pk"]
        pg_cur.execute(
            f"SELECT setval(pg_get_serial_sequence('{pg_table}', '{pk}'), COALESCE((SELECT MAX({pk}) FROM {pg_table}), 1), true);"
        )
        pg_conn.commit()

    ms_cur.close()
    pg_cur.close()
    print(f"[DONE] {pg_table}: {total_copied:,} rows total.")


def main():
    parser = argparse.ArgumentParser(description="Migrate ANANDA SQL Server tables to PostgreSQL.")
    parser.add_argument("--truncate", action="store_true", help="Truncate PostgreSQL tables before copying.")
    parser.add_argument("--batch-size", type=int, default=50000, help="Rows per COPY batch (default: 50000).")
    parser.add_argument("--tables", type=str, default="", help="Comma-separated PostgreSQL table names to migrate.")
    args = parser.parse_args()

    pg_host = os.getenv("PG_HOST", "localhost")
    pg_port = int(os.getenv("PG_PORT", "5432"))
    pg_db = os.getenv("PG_DATABASE", "ananda")
    pg_user = os.getenv("PG_USER", "postgres")
    pg_pass = os.getenv("PG_PASSWORD", "postgres")
    mssql_str = os.getenv("MSSQL_CONN_STR", "")

    if not mssql_str:
        print("ERROR: MSSQL_CONN_STR is missing in .env")
        sys.exit(1)

    ensure_postgres_database(pg_host, pg_port, pg_user, pg_pass, pg_db)

    pg_conn = psycopg2.connect(host=pg_host, port=pg_port, user=pg_user, password=pg_pass, dbname=pg_db)
    apply_schema(pg_conn)

    ms_conn = pyodbc.connect(mssql_str, timeout=15)

    selected = {t.strip().lower() for t in args.tables.split(",") if t.strip()} if args.tables else None

    for spec in TABLE_SPECS:
        if selected and spec["pg_table"] not in selected:
            continue
        migrate_table(ms_conn, pg_conn, spec, batch_size=args.batch_size, truncate=args.truncate)

    ms_conn.close()
    pg_conn.close()
    print("Migration completed successfully.")


if __name__ == "__main__":
    main()
