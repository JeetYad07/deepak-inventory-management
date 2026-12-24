import math
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.core.config import settings
from app.core.passwords import check_new_password
from app.core.security import get_password_hash, verify_password, create_access_token
from app.models.user import User, UserRole
from app.repositories.user import UserRepository
from app.schemas.token import Token
from app.schemas.user import SupervisorCreate, SupervisorUpdate, UserCreate, UserResponse


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.user_repo = UserRepository(db)

    def authenticate_user(self, login: str, password: str) -> User:
        # Locked so that guesses sent at the same moment are still counted one by one
        user = self.user_repo.get_by_login(login, lock=True)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not self._password_matches(user, password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User account is inactive"
            )
        return user

    def _password_matches(self, user: User, password: str) -> bool:
        """Check a password and count wrong ones. The user row must be locked."""
        now = datetime.now(timezone.utc)
        locked_until = user.locked_until
        if locked_until and locked_until.tzinfo is None:  # SQLite drops the time zone
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until and locked_until > now:
            self._refuse_until(locked_until, now)

        if verify_password(password, user.hashed_password):
            user.failed_logins = 0
            user.locked_until = None
            self.db.commit()
            return True

        user.failed_logins += 1
        if user.failed_logins >= settings.MAX_WRONG_PASSWORDS:
            user.failed_logins = 0
            user.locked_until = now + timedelta(minutes=settings.WRONG_PASSWORD_WAIT_MINUTES)
            locked_until = user.locked_until
            self.db.commit()
            self._refuse_until(locked_until, now)
        self.db.commit()
        return False

    @staticmethod
    def _refuse_until(locked_until: datetime, now: datetime) -> None:
        seconds = math.ceil((locked_until - now).total_seconds())
        minutes = math.ceil(seconds / 60)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many wrong passwords. Try again in {minutes} minute{"" if minutes == 1 else "s"}.",
            headers={"Retry-After": str(seconds)},
        )

    def login(self, login: str, password: str) -> Token:
        return self._token_for(self.authenticate_user(login, password))

    def change_password(self, user: User, current_password: str, new_password: str) -> Token:
        self._require_suitable(new_password, user.role)
        user = self.user_repo.get_for_update(user.id)
        if not self._password_matches(user, current_password):
            # Not 401, which the app reads as "signed out"
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is wrong.")
        if new_password == current_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The new password must be different from the current one.",
            )
        self.set_password(user, new_password)
        return self._token_for(user)

    def add_supervisor(self, data: SupervisorCreate) -> User:
        self._require_suitable(data.password, UserRole.SUPERVISOR)
        self._require_free(data.username)
        return self.user_repo.create(
            User(
                username=data.username,
                full_name=data.full_name.strip(),
                hashed_password=get_password_hash(data.password),
                role=UserRole.SUPERVISOR,
                can_pay=data.can_pay,
            )
        )

    def update_supervisor(self, user_id: uuid.UUID, data: SupervisorUpdate) -> User:
        user = self.user_repo.get(user_id)
        if not user or user.role != UserRole.SUPERVISOR:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supervisor not found.")
        if data.password is not None:
            self._require_suitable(data.password, user.role)
        self._require_free(data.username, user)
        if data.can_pay is not None:
            user.can_pay = data.can_pay
        self.set_username(user, data.username)
        if data.password is not None:
            self.set_password(user, data.password)
        return user

    def set_username(self, user: User, username: str) -> User:
        self._require_free(username, user)
        user.username = username
        self.db.commit()
        self.db.refresh(user)
        return user

    def _require_free(self, username: str, user: Optional[User] = None) -> None:
        holder = self.user_repo.get_by_login(username)
        if holder and holder is not user:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This login name is already taken.")

    @staticmethod
    def _require_suitable(password: str, role: UserRole) -> None:
        try:
            check_new_password(password, role)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    def set_password(self, user: User, new_password: str) -> None:
        """Store a new password and sign out every phone that used the old one."""
        user.hashed_password = get_password_hash(new_password)
        user.token_version = User.token_version + 1
        user.failed_logins = 0
        user.locked_until = None
        self.db.commit()
        self.db.refresh(user)

    def list_supervisors(self) -> List[User]:
        return self.user_repo.list_supervisors()

    def _token_for(self, user: User) -> Token:
        stays = timedelta(days=settings.SUPERVISOR_SIGN_IN_DAYS) if user.role == UserRole.SUPERVISOR else None
        access_token = create_access_token(
            subject=str(user.id),
            role=user.role.value,
            expires_delta=stays,
            token_version=user.token_version,
        )
        return Token(
            access_token=access_token,
            token_type="bearer",
            user=UserResponse.model_validate(user)
        )

    def create_user(self, user_in: UserCreate) -> User:
        existing = self.user_repo.get_by_email(user_in.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user with this email already exists"
            )
        self._require_suitable(user_in.password, user_in.role)
        hashed_password = get_password_hash(user_in.password)
        db_user = User(
            email=user_in.email.strip().lower(),
            full_name=user_in.full_name,
            hashed_password=hashed_password,
            role=user_in.role,
            is_active=True
        )
        return self.user_repo.create(db_user)
