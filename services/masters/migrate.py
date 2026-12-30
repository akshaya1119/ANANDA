"""Create the VKSU tenant database if it is missing, then run Alembic to head."""
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from app.config import get_settings

url = get_settings().UNIVERSITIES["VKSU"]  # same single tenant as alembic/env.py
engine = create_engine(url.set(database="master"), isolation_level="AUTOCOMMIT")
with engine.connect() as conn:
    if conn.scalar(text("SELECT DB_ID(:name)"), {"name": url.database}) is None:
        conn.exec_driver_sql(f"CREATE DATABASE [{url.database}]")
engine.dispose()

command.upgrade(Config("alembic.ini"), "head")
