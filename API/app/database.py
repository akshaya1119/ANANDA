from typing import Generator
import psycopg2
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from app.config import get_settings

settings = get_settings()

engine = create_engine(
    settings.DATABASE_URL,
    pool_size=20,
    max_overflow=30,
    pool_pre_ping=True,
    pool_recycle=1800,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_database_exists() -> None:
    conn = psycopg2.connect(
        host=settings.PG_HOST,
        port=settings.PG_PORT,
        user=settings.PG_USER,
        password=settings.PG_PASSWORD,
        dbname="postgres",
    )
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (settings.PG_DATABASE,))
            if not cur.fetchone():
                cur.execute(f'CREATE DATABASE "{settings.PG_DATABASE}";')
                print(f"[ANANDA] Created PostgreSQL database '{settings.PG_DATABASE}'.")
    finally:
        conn.close()


def init_postgres_schema() -> None:
    """
    Ensures target PostgreSQL database, tables, and performance indexes exist.
    Safe and idempotent on every startup.
    """
    import app.models  # noqa: F401 - register all ORM metadata

    _ensure_database_exists()
    Base.metadata.create_all(bind=engine)

    with engine.begin() as conn:
        # Performance indexes matching 25M+ row queries (safe if already exist)
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_barcodes_chk_err_id ON barcodes (chk, err, id);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_barcodes_rollno_paper ON barcodes (rollno, paper_code);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_barcodes_copy_code ON barcodes (copy_code);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_barcodes_barcode ON barcodes (barcode);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_barcodes_course_folder ON barcodes (course, folder);"))

        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_regdata_rollno ON regdata (rollno);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_regdata_enroll_no ON regdata (enroll_no);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_regdata_pcode ON regdata (pcode);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_regdata_paper_code ON regdata (paper_code);"))

        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_copy_coding_bcode ON copy_coding (bcode);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_barcode_locks_exp ON barcode_locks (expires_at, locked_by);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_corr_log_barcode_id ON barcode_correction_log (barcode_id, corrected_at DESC);"))
