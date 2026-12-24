import uuid
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.master_data import (
    Component,
    Product,
    ProductSize,
    WorkType,
    Worker,
    WorkerStatus,
)
from app.repositories.base import BaseRepository


class ProductRepository(BaseRepository[Product]):
    def __init__(self, db: Session):
        super().__init__(Product, db)

    def get_by_code(self, code: str) -> Optional[Product]:
        stmt = (
            select(Product)
            .options(joinedload(Product.sizes))
            .where(Product.code == code.strip())
        )
        return self.db.scalars(stmt).unique().first()

    def get_with_sizes(self, id: uuid.UUID) -> Optional[Product]:
        stmt = (
            select(Product)
            .options(joinedload(Product.sizes))
            .where(Product.id == id)
        )
        return self.db.scalars(stmt).unique().first()

    def get_all_with_sizes(self, skip: int = 0, limit: int = 100, active_only: bool = False) -> List[Product]:
        stmt = select(Product).options(joinedload(Product.sizes))
        if active_only:
            stmt = stmt.where(Product.is_active == True)
        stmt = stmt.order_by(Product.name, Product.id).offset(skip).limit(limit)
        return list(self.db.scalars(stmt).unique().all())

    def get_size_by_name(self, product_id: uuid.UUID, size_name: str) -> Optional[ProductSize]:
        stmt = select(ProductSize).where(
            ProductSize.product_id == product_id,
            ProductSize.size_name == size_name.strip()
        )
        return self.db.scalars(stmt).first()

    def get_size_by_id(self, size_id: uuid.UUID) -> Optional[ProductSize]:
        return self.db.get(ProductSize, size_id)

    def get_sizes_for_product(self, product_id: uuid.UUID) -> List[ProductSize]:
        stmt = (
            select(ProductSize)
            .where(ProductSize.product_id == product_id)
            .order_by(ProductSize.size_name)
        )
        return list(self.db.scalars(stmt).all())

    def add_size(
        self,
        product_id: uuid.UUID,
        size_name: str,
        is_active: bool = True,
        piece_weight_grams: Optional[Decimal] = None,
    ) -> ProductSize:
        new_size = ProductSize(
            product_id=product_id,
            size_name=size_name.strip(),
            is_active=is_active,
            piece_weight_grams=piece_weight_grams
        )
        self.db.add(new_size)
        self.db.commit()
        self.db.refresh(new_size)
        return new_size


class ComponentRepository(BaseRepository[Component]):
    def __init__(self, db: Session):
        super().__init__(Component, db)

    def get_by_code(self, code: str) -> Optional[Component]:
        stmt = select(Component).where(Component.code == code.strip())
        return self.db.scalars(stmt).first()

    def get_all(self, skip: int = 0, limit: int = 100, active_only: bool = False) -> List[Component]:
        stmt = select(Component)
        if active_only:
            stmt = stmt.where(Component.is_active == True)
        stmt = stmt.order_by(Component.name, Component.id).offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())


class WorkerRepository(BaseRepository[Worker]):
    def __init__(self, db: Session):
        super().__init__(Worker, db)

    def get_by_code(self, worker_code: str) -> Optional[Worker]:
        stmt = select(Worker).where(Worker.worker_code == worker_code.strip())
        return self.db.scalars(stmt).first()

    def get_all(self, skip: int = 0, limit: int = 100, status: Optional[WorkerStatus] = None) -> List[Worker]:
        stmt = select(Worker)
        if status:
            stmt = stmt.where(Worker.status == status)
        stmt = stmt.order_by(Worker.name, Worker.id).offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())


class WorkTypeRepository(BaseRepository[WorkType]):
    def __init__(self, db: Session):
        super().__init__(WorkType, db)

    def get_by_code(self, code: str) -> Optional[WorkType]:
        stmt = select(WorkType).where(WorkType.code == code.strip())
        return self.db.scalars(stmt).first()

    def get_all(self, skip: int = 0, limit: int = 100, active_only: bool = False) -> List[WorkType]:
        stmt = select(WorkType)
        if active_only:
            stmt = stmt.where(WorkType.is_active == True)
        stmt = stmt.order_by(WorkType.name, WorkType.id).offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())
