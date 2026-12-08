from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.user import ROLE_ADMIN, ROLE_USER, User
from app.security import passwords
from app.utils import ApiError, utcnow


def register_user(email: str, full_name: str, password: str, role: str = ROLE_USER) -> User:
    if role == ROLE_ADMIN and db.session.execute(select(User.id).where(User.role == ROLE_ADMIN)).first():
        raise ApiError(409, "ADMIN_ALREADY_EXISTS", "The administrator account has already been created.")
    if db.session.execute(select(User.id).where(User.email == email)).first():
        raise ApiError(409, "EMAIL_EXISTS", "An account with this email already exists.")
    user = User(email=email, full_name=full_name, password_hash=passwords.hash_password(password), role=role)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:  # lost a race with a concurrent registration
        db.session.rollback()
        raise ApiError(409, "EMAIL_EXISTS", "An account with this email already exists.")
    return user


def authenticate(email: str, password: str) -> User:
    """Return the user or raise one generic error, whichever part was wrong."""
    user = db.session.execute(select(User).where(User.email == email)).scalar_one_or_none()
    stored = user.password_hash if user else passwords.dummy_hash()
    valid = passwords.verify_password(stored, password)
    if not user or not valid:
        raise ApiError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.")
    if not user.is_active:
        raise ApiError(403, "ACCOUNT_DISABLED", "This account has been deactivated. Contact an administrator.")
    if passwords.needs_rehash(user.password_hash):
        user.password_hash = passwords.hash_password(password)
    user.last_login_at = utcnow()
    db.session.flush()  # the route commits this together with the LOGIN audit event
    return user
