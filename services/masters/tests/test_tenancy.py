import pytest

from app.tenancy import UnknownUniversityError, resolve_university_db


def test_resolve_university_db_returns_session_for_known_code():
    session = resolve_university_db("VKSU")
    assert session.bind.url.database == "DB_VKSU"


def test_resolve_university_db_raises_for_unknown_code():
    with pytest.raises(UnknownUniversityError):
        resolve_university_db("NOPE")
