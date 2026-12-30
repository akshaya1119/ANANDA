from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_sessionmaker


class UnknownUniversityError(Exception):
    pass


def resolve_university_db(university_code: str) -> Session:
    universities = get_settings().UNIVERSITIES
    if university_code not in universities:
        raise UnknownUniversityError(university_code)

    SessionLocal = get_sessionmaker(university_code, universities[university_code])
    return SessionLocal()
