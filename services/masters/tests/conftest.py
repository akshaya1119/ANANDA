import pytest

from app.config import get_settings
from app.database import get_engine, get_sessionmaker


@pytest.fixture
def db_session():
    url = get_settings().UNIVERSITIES["VKSU"]
    engine = get_engine("VKSU", url)
    SessionLocal = get_sessionmaker("VKSU", url)
    connection = engine.connect()
    transaction = connection.begin()
    session = SessionLocal(bind=connection)
    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()
