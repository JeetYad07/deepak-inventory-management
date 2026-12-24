import uuid
from datetime import datetime
from typing import Annotated, Optional
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from app.core.config import PUBLIC_PASSWORDS
from app.models.user import UserRole


def check_new_password(value: str) -> str:
    # bcrypt reads no further than this
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password cannot be longer than 72 bytes.")
    if value in PUBLIC_PASSWORDS:
        raise ValueError("This password is a published example. Choose another.")
    return value


NewPassword = Annotated[str, Field(min_length=8), AfterValidator(check_new_password)]


class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    role: UserRole = UserRole.SUPERVISOR
    is_active: bool = True


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str
    password: NewPassword
    role: UserRole = UserRole.SUPERVISOR


class PasswordChange(BaseModel):
    current_password: str
    new_password: NewPassword


class PasswordReset(BaseModel):
    new_password: NewPassword


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    password: Optional[str] = None
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
