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

        # Master tables indexes
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_college_subjects_clg_crs ON college_subjects (college_id, course_id, semester);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_copyreceiving_ctr_pap ON copyreceiving (center_code, paper_code);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_exam_centre_clg_crs ON exam_centre (college_id, course_id, centre_id);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_exam_form_enroll ON exam_form (enroll_no);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_exam_form_clg_crs ON exam_form (college_id, course_id, semester);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_exam_marks_rollno ON exam_marks (rollno);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_exam_marks_enroll ON exam_marks (enroll_no);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_exam_marks_barcode ON exam_marks (barcode);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_exam_marks_conf_code ON exam_marks (conf_code);"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_scheme_crs_sem ON scheme (course_id, semester, pap_code);"))

        # Idempotent column additions for project-based workflow integration
        alter_statements = [
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS role VARCHAR(30) NOT NULL DEFAULT 'operator';",
            "UPDATE users SET role = 'admin' WHERE LOWER(username) = 'akmish';",
            "UPDATE users SET role = 'operator' WHERE LOWER(username) <> 'akmish' AND NOT EXISTS (SELECT 1 FROM project_audit_logs WHERE operation IN ('CREATE_USER', 'UPDATE_USER'));",
            "ALTER TABLE barcodes ADD COLUMN IF NOT EXISTS project_id INTEGER;",
            "ALTER TABLE regdata ADD COLUMN IF NOT EXISTS project_id INTEGER;",
            "ALTER TABLE copy_coding ADD COLUMN IF NOT EXISTS project_id INTEGER;",
            "ALTER TABLE copy_coding ADD COLUMN IF NOT EXISTS paper_name VARCHAR(255);",
            "ALTER TABLE copy_coding ADD COLUMN IF NOT EXISTS paper_code_part VARCHAR(30);",
            "ALTER TABLE copy_coding ADD COLUMN IF NOT EXISTS serial_number_part VARCHAR(30);",
            "ALTER TABLE copy_coding ADD COLUMN IF NOT EXISTS serial_int INTEGER;",
            "ALTER TABLE copy_coding ADD COLUMN IF NOT EXISTS center_code VARCHAR(50);",
            "ALTER TABLE copy_coding ADD COLUMN IF NOT EXISTS course_id VARCHAR(50);",
            "ALTER TABLE copy_coding ADD COLUMN IF NOT EXISTS college_id VARCHAR(50);",
            "ALTER TABLE copy_coding ADD COLUMN IF NOT EXISTS starting_omr_no VARCHAR(20);",
            "ALTER TABLE copy_coding ADD COLUMN IF NOT EXISTS workflow_type VARCHAR(50);",
            "ALTER TABLE copy_coding ADD COLUMN IF NOT EXISTS status VARCHAR(30) DEFAULT 'CONFIRMED';",
            "ALTER TABLE copyreceiving ADD COLUMN IF NOT EXISTS project_id INTEGER;",
            "ALTER TABLE copyreceiving ADD COLUMN IF NOT EXISTS paper_name VARCHAR(255);",
            "ALTER TABLE copyreceiving ADD COLUMN IF NOT EXISTS updated_by VARCHAR(100);",
            "ALTER TABLE copyreceiving ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ;",
            "ALTER TABLE exam_centre ADD COLUMN IF NOT EXISTS project_id INTEGER;",
            "ALTER TABLE scheme ADD COLUMN IF NOT EXISTS project_id INTEGER;",
            "CREATE INDEX IF NOT EXISTS ix_barcodes_project_id ON barcodes (project_id);",
            "CREATE INDEX IF NOT EXISTS ix_regdata_project_id ON regdata (project_id);",
            "CREATE INDEX IF NOT EXISTS ix_copy_coding_project_id ON copy_coding (project_id);",
            "CREATE INDEX IF NOT EXISTS ix_copyreceiving_project_id ON copyreceiving (project_id);",
            "CREATE INDEX IF NOT EXISTS ix_exam_centre_project_id ON exam_centre (project_id);",
            "CREATE INDEX IF NOT EXISTS ix_scheme_project_id ON scheme (project_id);",
        ]
        for stmt in alter_statements:
            conn.execute(text(stmt))
