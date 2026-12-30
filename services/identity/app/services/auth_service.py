from sqlalchemy.orm import Session

from app.models import User, UserUniversityRole
from app.security import verify_password

DEFAULT_ROLE = "guest"


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.query(User).filter(User.username == username).first()
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


def resolve_role_for_university(db: Session, user_id: int, university_id: int | None) -> str:
    binding = (
        db.query(UserUniversityRole)
        .filter(
            UserUniversityRole.user_id == user_id,
            UserUniversityRole.university_id == university_id,
        )
        .first()
    )
    if binding is None:
        return DEFAULT_ROLE
    return binding.role.name
