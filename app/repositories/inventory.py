import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.models.inventory import (
    AdjustmentStatus,
    ComponentStock,
    MaterialIssue,
    MaterialIssueItem,
    MaterialMovementType,
    MaterialReturn,
    MaterialReturnItem,
    ProcessingBatch,
    ProcessingOutput,
    SegregationBatch,
    SegregationItem,
    SegregationStatus,
    StockAdjustment,
    StockTransaction,
    StockTransactionType,
)
from app.repositories.base import BaseRepository


class ProcessingRepository(BaseRepository[ProcessingBatch]):
    def __init__(self, db: Session):
        super().__init__(ProcessingBatch, db)

    def get_by_batch_number(self, batch_number: str) -> Optional[ProcessingBatch]:
        stmt = (
            select(ProcessingBatch)
            .options(joinedload(ProcessingBatch.outputs))
            .where(ProcessingBatch.batch_number == batch_number.strip())
        )
        return self.db.scalars(stmt).unique().first()

    def get_with_outputs(self, id: uuid.UUID) -> Optional[ProcessingBatch]:
        stmt = (
            select(ProcessingBatch)
            .options(joinedload(ProcessingBatch.outputs))
            .where(ProcessingBatch.id == id)
        )
        return self.db.scalars(stmt).unique().first()

    def get_all_with_outputs(self, skip: int = 0, limit: int = 100) -> List[ProcessingBatch]:
        stmt = (
            select(ProcessingBatch)
            .options(joinedload(ProcessingBatch.outputs))
            .order_by(desc(ProcessingBatch.created_at))
            .offset(skip)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).unique().all())


class SegregationRepository(BaseRepository[SegregationBatch]):
    def __init__(self, db: Session):
        super().__init__(SegregationBatch, db)

    def get_by_batch_number(self, batch_number: str) -> Optional[SegregationBatch]:
        stmt = (
            select(SegregationBatch)
            .options(joinedload(SegregationBatch.items))
            .where(SegregationBatch.batch_number == batch_number.strip())
        )
        return self.db.scalars(stmt).unique().first()

    def get_with_items(self, id: uuid.UUID) -> Optional[SegregationBatch]:
        stmt = (
            select(SegregationBatch)
            .options(joinedload(SegregationBatch.items))
            .where(SegregationBatch.id == id)
        )
        return self.db.scalars(stmt).unique().first()

    def get_all_with_items(self, skip: int = 0, limit: int = 100) -> List[SegregationBatch]:
        stmt = (
            select(SegregationBatch)
            .options(joinedload(SegregationBatch.items))
            .order_by(desc(SegregationBatch.created_at))
            .offset(skip)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).unique().all())


class StockRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_stock(
        self,
        product_id: uuid.UUID,
        product_size_id: uuid.UUID,
        component_id: uuid.UUID,
        for_update: bool = False,
    ) -> Optional[ComponentStock]:
        stmt = select(ComponentStock).where(
            ComponentStock.product_id == product_id,
            ComponentStock.product_size_id == product_size_id,
            ComponentStock.component_id == component_id,
        )
        if for_update:
            # PostgreSQL row-level lock
            stmt = stmt.with_for_update()
        return self.db.scalars(stmt).first()

    def get_or_create_stock(
        self,
        product_id: uuid.UUID,
        product_size_id: uuid.UUID,
        component_id: uuid.UUID,
        unit: str = "PCS",
        for_update: bool = False,
    ) -> ComponentStock:
        stock = self.get_stock(product_id, product_size_id, component_id, for_update=for_update)
        if not stock:
            stock = ComponentStock(
                product_id=product_id,
                product_size_id=product_size_id,
                component_id=component_id,
                quantity=Decimal("0.000"),
                unit=unit,
            )
            self.db.add(stock)
            self.db.flush()
            if for_update:
                stock = self.get_stock(product_id, product_size_id, component_id, for_update=True)
        return stock

    def record_stock_transaction(
        self,
        transaction_type: StockTransactionType,
        product_id: uuid.UUID,
        product_size_id: uuid.UUID,
        component_id: uuid.UUID,
        quantity_delta: Decimal,
        balance_after: Decimal,
        unit: str,
        reference_type: str,
        reference_id: uuid.UUID,
        created_by_id: uuid.UUID,
        remarks: Optional[str] = None,
        transaction_date: Optional[datetime] = None,
    ) -> StockTransaction:
        tx = StockTransaction(
            transaction_type=transaction_type,
            product_id=product_id,
            product_size_id=product_size_id,
            component_id=component_id,
            quantity=quantity_delta,
            balance_after=balance_after,
            unit=unit,
            reference_type=reference_type,
            reference_id=reference_id,
            transaction_date=transaction_date or datetime.now(timezone.utc),
            created_by_id=created_by_id,
            remarks=remarks,
        )
        self.db.add(tx)
        self.db.flush()
        return tx

    def list_stocks(
        self,
        component_id: Optional[uuid.UUID] = None,
        product_id: Optional[uuid.UUID] = None,
        product_size_id: Optional[uuid.UUID] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[ComponentStock]:
        stmt = select(ComponentStock)
        if component_id:
            stmt = stmt.where(ComponentStock.component_id == component_id)
        if product_id:
            stmt = stmt.where(ComponentStock.product_id == product_id)
        if product_size_id:
            stmt = stmt.where(ComponentStock.product_size_id == product_size_id)
        stmt = stmt.offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())

    def list_transactions(
        self,
        product_id: Optional[uuid.UUID] = None,
        product_size_id: Optional[uuid.UUID] = None,
        component_id: Optional[uuid.UUID] = None,
        transaction_type: Optional[StockTransactionType] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[StockTransaction]:
        stmt = select(StockTransaction).order_by(desc(StockTransaction.transaction_date))
        if product_id:
            stmt = stmt.where(StockTransaction.product_id == product_id)
        if product_size_id:
            stmt = stmt.where(StockTransaction.product_size_id == product_size_id)
        if component_id:
            stmt = stmt.where(StockTransaction.component_id == component_id)
        if transaction_type:
            stmt = stmt.where(StockTransaction.transaction_type == transaction_type)
        stmt = stmt.offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())


class MaterialIssueRepository(BaseRepository[MaterialIssue]):
    def __init__(self, db: Session):
        super().__init__(MaterialIssue, db)

    def get_by_issue_number(self, issue_number: str) -> Optional[MaterialIssue]:
        stmt = (
            select(MaterialIssue)
            .options(joinedload(MaterialIssue.items))
            .where(MaterialIssue.issue_number == issue_number.strip())
        )
        return self.db.scalars(stmt).unique().first()

    def get_with_items(self, id: uuid.UUID) -> Optional[MaterialIssue]:
        stmt = (
            select(MaterialIssue)
            .options(joinedload(MaterialIssue.items), joinedload(MaterialIssue.returns))
            .where(MaterialIssue.id == id)
        )
        return self.db.scalars(stmt).unique().first()

    def get_all_with_items(self, skip: int = 0, limit: int = 100, worker_id: Optional[uuid.UUID] = None) -> List[MaterialIssue]:
        stmt = (
            select(MaterialIssue)
            .options(joinedload(MaterialIssue.items))
            .order_by(desc(MaterialIssue.created_at))
        )
        if worker_id:
            stmt = stmt.where(MaterialIssue.worker_id == worker_id)
        stmt = stmt.offset(skip).limit(limit)
        return list(self.db.scalars(stmt).unique().all())

    def get_issue_item(self, item_id: uuid.UUID, for_update: bool = False) -> Optional[MaterialIssueItem]:
        stmt = select(MaterialIssueItem).where(MaterialIssueItem.id == item_id)
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalars(stmt).first()


class StockAdjustmentRepository(BaseRepository[StockAdjustment]):
    def __init__(self, db: Session):
        super().__init__(StockAdjustment, db)

    def get_by_number(self, adjustment_number: str) -> Optional[StockAdjustment]:
        stmt = select(StockAdjustment).where(StockAdjustment.adjustment_number == adjustment_number.strip())
        return self.db.scalars(stmt).first()

    def list_adjustments(
        self,
        status: Optional[AdjustmentStatus] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[StockAdjustment]:
        stmt = select(StockAdjustment).order_by(desc(StockAdjustment.created_at))
        if status:
            stmt = stmt.where(StockAdjustment.status == status)
        stmt = stmt.offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())
