from typing import List, Optional
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    def __init__(self, db: Session):
        super().__init__(User, db)

    def get_by_email(self, email: str) -> Optional[User]:
        stmt = select(User).where(User.email == email.strip().lower())
        return self.db.scalars(stmt).first()

    def get_by_login(self, login: str, lock: bool = False) -> Optional[User]:
        """Find someone by username or email."""
        login = login.strip().lower()
        stmt = select(User).where(or_(User.username == login, User.email == login))
        if lock:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        return self.db.scalars(stmt).first()

    def list_supervisors(self) -> List[User]:
        stmt = select(User).where(User.role == UserRole.SUPERVISOR).order_by(User.full_name, User.id)
        return list(self.db.scalars(stmt))
