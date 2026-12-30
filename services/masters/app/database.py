from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()

_engines: dict[str, Engine] = {}
_sessionmakers: dict[str, sessionmaker] = {}


def get_engine(university_code: str, url) -> Engine:
    if university_code not in _engines:
        _engines[university_code] = create_engine(
            url,
            pool_size=20,
            max_overflow=30,
            pool_pre_ping=True,
            pool_recycle=1800,
            echo=False,
        )
    return _engines[university_code]


def get_sessionmaker(university_code: str, url) -> sessionmaker:
    if university_code not in _sessionmakers:
        engine = get_engine(university_code, url)
        _sessionmakers[university_code] = sessionmaker(
            autocommit=False, autoflush=False, bind=engine
        )
    return _sessionmakers[university_code]
