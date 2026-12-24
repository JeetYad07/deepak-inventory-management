import re
import uuid
from datetime import datetime
from typing import Annotated, Optional
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from app.models.user import UserRole


def clean_username(value: str) -> str:
    value = value.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,29}", value):
        raise ValueError("A login name needs 2 to 30 letters or digits, without spaces.")
    return value


Username = Annotated[str, AfterValidator(clean_username)]


class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    role: UserRole = UserRole.SUPERVISOR
    is_active: bool = True


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    role: UserRole = UserRole.SUPERVISOR


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class UsernameChange(BaseModel):
    username: Username


class SupervisorCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    username: Username
    password: str
    can_pay: bool = False


class SupervisorUpdate(BaseModel):
    username: Username
    # Left out to keep the current ones
    password: Optional[str] = None
    can_pay: Optional[bool] = None


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    password: Optional[str] = None
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    id: uuid.UUID
    username: Optional[str]
    email: Optional[EmailStr]
    full_name: str
    role: UserRole
    can_pay: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
