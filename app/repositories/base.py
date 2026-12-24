from typing import Any, Generic, List, Optional, Type, TypeVar
import uuid
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    def __init__(self, model: Type[ModelType], db: Session):
        self.model = model
        self.db = db

    def get(self, id: uuid.UUID) -> Optional[ModelType]:
        return self.db.get(self.model, id)

    def get_for_update(self, id: uuid.UUID) -> Optional[ModelType]:
        """Lock the row until the transaction ends and load its current values."""
        return self.db.get(self.model, id, with_for_update=True, populate_existing=True)

    def get_all(self, skip: int = 0, limit: int = 100) -> List[ModelType]:
        stmt = select(self.model).offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())

    def count(self) -> int:
        return self.db.scalar(select(func.count()).select_from(self.model))

    def name_in_use(self, name: str, except_id: Optional[uuid.UUID] = None) -> bool:
        """Whether a switched-on row has this name, ignoring capitals."""
        stmt = select(self.model.id).where(self.model.is_active, func.lower(self.model.name) == name.lower())
        if except_id:
            stmt = stmt.where(self.model.id != except_id)
        return self.db.scalars(stmt.limit(1)).first() is not None

    def create(self, obj_in: ModelType) -> ModelType:
        self.db.add(obj_in)
        self.db.commit()
        self.db.refresh(obj_in)
        return obj_in

    def update(self, db_obj: ModelType, obj_in: dict[str, Any]) -> ModelType:
        for field, value in obj_in.items():
            if hasattr(db_obj, field) and value is not None:
                setattr(db_obj, field, value)
        self.db.commit()
        self.db.refresh(db_obj)
        return db_obj

    def delete(self, id: uuid.UUID) -> bool:
        obj = self.get(id)
        if obj:
            self.db.delete(obj)
            self.db.commit()
            return True
        return False
