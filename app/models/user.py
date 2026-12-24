import enum
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Enum, Integer, String, false
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class UserRole(str, enum.Enum):
    OWNER = "OWNER"
    SUPERVISOR = "SUPERVISOR"


class User(Base, TimestampMixin):
    __tablename__ = "users"

    # People sign in with either. A username never contains @, so the two cannot be confused
    username: Mapped[Optional[str]] = mapped_column(String(30), unique=True, index=True, nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True, index=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False),
        default=UserRole.SUPERVISOR,
        nullable=False,
        index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Lets a supervisor see wages and record payments. Owners always may
    can_pay: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    # Raised when the password changes, which ends every older sign-in
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
