from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    def __init__(self, db: Session):
        super().__init__(User, db)

    def get_by_email(self, email: str, lock: bool = False) -> Optional[User]:
        stmt = select(User).where(User.email == email.strip().lower())
        if lock:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        return self.db.scalars(stmt).first()

    def list_supervisors(self) -> List[User]:
        stmt = select(User).where(User.role == UserRole.SUPERVISOR).order_by(User.full_name, User.email)
        return list(self.db.scalars(stmt))
