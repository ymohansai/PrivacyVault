import uuid

from sqlalchemy import Boolean, Date, DateTime, Index, String

from app.extensions import db
from app.utils import iso, utcnow

ROLE_USER = "USER"
ROLE_ADMIN = "ADMIN"


class User(db.Model):
    __tablename__ = "users"
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    id = db.Column(db.Integer, primary_key=True)                       # internal only
    uuid = db.Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    email = db.Column(String(254), unique=True, nullable=False)        # stored lowercase
    full_name = db.Column(String(100), nullable=False)
    password_hash = db.Column(String(255), nullable=False)
    role = db.Column(String(10), nullable=False, default=ROLE_USER, server_default=ROLE_USER)
    is_active = db.Column(Boolean, nullable=False, default=True, server_default=db.true())
    phone_number = db.Column(String(32), nullable=True)
    gender = db.Column(String(24), nullable=True)
    location = db.Column(String(120), nullable=True)
    date_of_birth = db.Column(Date, nullable=True)
    profile_picture_key = db.Column(String(128), nullable=True)
    profile_picture_mime = db.Column(String(32), nullable=True)
    theme = db.Column(String(5), nullable=False, default="LIGHT", server_default="LIGHT")
    created_at = db.Column(DateTime, nullable=False, default=utcnow)
    last_login_at = db.Column(DateTime, nullable=True)

    def to_public(self) -> dict:
        """Never includes internal ID or password hash."""
        return {
            "id": self.uuid,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "is_active": self.is_active,
            "created_at": iso(self.created_at),
        }

    def to_profile(self) -> dict:
        return {
            **self.to_public(),
            "theme": self.theme,
            "phone_number": self.phone_number,
            "gender": self.gender,
            "location": self.location,
            "date_of_birth": self.date_of_birth.isoformat() if self.date_of_birth else None,
            "has_profile_picture": bool(self.profile_picture_key),
        }
