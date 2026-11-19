import uuid
from datetime import date
from typing import List, Optional
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.models.production import (
    PackingRecord,
    ProductionBatch,
    ProductionBatchStatus,
    QualityRecord,
)
from app.repositories.base import BaseRepository


class ProductionRepository(BaseRepository[ProductionBatch]):
    def __init__(self, db: Session):
        super().__init__(ProductionBatch, db)

    def get_by_batch_number(self, batch_number: str) -> Optional[ProductionBatch]:
        stmt = (
            select(ProductionBatch)
            .options(joinedload(ProductionBatch.quality_records))
            .where(ProductionBatch.batch_number == batch_number.strip())
        )
        return self.db.scalars(stmt).unique().first()

    def get_with_quality(self, id: uuid.UUID) -> Optional[ProductionBatch]:
        stmt = (
            select(ProductionBatch)
            .options(
                joinedload(ProductionBatch.quality_records),
                joinedload(ProductionBatch.product),
                joinedload(ProductionBatch.product_size),
            )
            .where(ProductionBatch.id == id)
        )
        return self.db.scalars(stmt).unique().first()

    def list_batches(
        self,
        product_id: Optional[uuid.UUID] = None,
        product_size_id: Optional[uuid.UUID] = None,
        status: Optional[ProductionBatchStatus] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[ProductionBatch]:
        stmt = (
            select(ProductionBatch)
            .options(
                joinedload(ProductionBatch.quality_records),
                joinedload(ProductionBatch.product),
                joinedload(ProductionBatch.product_size),
            )
            .order_by(desc(ProductionBatch.production_date), desc(ProductionBatch.created_at))
        )
        if product_id:
            stmt = stmt.where(ProductionBatch.product_id == product_id)
        if product_size_id:
            stmt = stmt.where(ProductionBatch.product_size_id == product_size_id)
        if status:
            stmt = stmt.where(ProductionBatch.status == status)
        if start_date:
            stmt = stmt.where(ProductionBatch.production_date >= start_date)
        if end_date:
            stmt = stmt.where(ProductionBatch.production_date <= end_date)

        stmt = stmt.offset(skip).limit(limit)
        return list(self.db.scalars(stmt).unique().all())


class PackingRepository(BaseRepository[PackingRecord]):
    def __init__(self, db: Session):
        super().__init__(PackingRecord, db)

    def get_by_packing_number(self, packing_number: str) -> Optional[PackingRecord]:
        stmt = select(PackingRecord).where(PackingRecord.packing_number == packing_number.strip())
        return self.db.scalars(stmt).first()

    def list_records(
        self,
        product_id: Optional[uuid.UUID] = None,
        product_size_id: Optional[uuid.UUID] = None,
        production_batch_id: Optional[uuid.UUID] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[PackingRecord]:
        stmt = (
            select(PackingRecord)
            .options(
                joinedload(PackingRecord.product),
                joinedload(PackingRecord.product_size),
            )
            .order_by(desc(PackingRecord.packing_date), desc(PackingRecord.created_at))
        )
        if product_id:
            stmt = stmt.where(PackingRecord.product_id == product_id)
        if product_size_id:
            stmt = stmt.where(PackingRecord.product_size_id == product_size_id)
        if production_batch_id:
            stmt = stmt.where(PackingRecord.production_batch_id == production_batch_id)
        if start_date:
            stmt = stmt.where(PackingRecord.packing_date >= start_date)
        if end_date:
            stmt = stmt.where(PackingRecord.packing_date <= end_date)

        stmt = stmt.offset(skip).limit(limit)
        return list(self.db.scalars(stmt).unique().all())
