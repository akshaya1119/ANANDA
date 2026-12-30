from sqlalchemy.orm import Session

from app.models import University, User, UserUniversityRole
from app.security import verify_password

DEFAULT_ROLE = "guest"
BCRYPT_MAX_BYTES = 72


class InactiveUniversityError(Exception):
    pass


def authenticate(db: Session, username: str, password: str) -> User | None:
    # bcrypt raises on these, which would 500 only for usernames that exist
    if len(password.encode()) > BCRYPT_MAX_BYTES or "\x00" in password:
        return None
    user = db.query(User).filter(User.username == username).first()
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        return None
    return user


def resolve_role_for_university(db: Session, user_id: int, university_code: str | None) -> str:
    """Takes the university code, the same value the token's university_id claim carries."""
    if university_code is None:
        return DEFAULT_ROLE
    university = db.query(University).filter(University.code == university_code).first()
    if university is None:
        return DEFAULT_ROLE
    if not university.is_active:
        raise InactiveUniversityError(university_code)
    binding = (
        db.query(UserUniversityRole)
        .filter(
            UserUniversityRole.user_id == user_id,
            UserUniversityRole.university_id == university.id,
        )
        .order_by(UserUniversityRole.id)  # several roles at one university: earliest binding wins
        .first()
    )
    if binding is None:
        return DEFAULT_ROLE
    return binding.role.name
