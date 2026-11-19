import uuid
from datetime import date
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.daily_work import DailyWorkEntry, EntryMethod, WorkRate, WorkerPayment
from app.repositories.base import BaseRepository


class WorkRateRepository(BaseRepository[WorkRate]):
    def __init__(self, db: Session):
        super().__init__(WorkRate, db)

    def get_applicable_rate(
        self,
        work_type_id: uuid.UUID,
        product_id: Optional[uuid.UUID] = None,
        product_size_id: Optional[uuid.UUID] = None,
    ) -> Optional[Decimal]:
        # 1. Check exact match: work_type + product + size
        if product_id and product_size_id:
            stmt = select(WorkRate.rate).where(
                WorkRate.work_type_id == work_type_id,
                WorkRate.product_id == product_id,
                WorkRate.product_size_id == product_size_id,
                WorkRate.is_active == True,
            ).order_by(desc(WorkRate.effective_from))
            rate = self.db.scalars(stmt).first()
            if rate is not None:
                return rate

        # 2. Check work_type + product
        if product_id:
            stmt = select(WorkRate.rate).where(
                WorkRate.work_type_id == work_type_id,
                WorkRate.product_id == product_id,
                WorkRate.product_size_id.is_(None),
                WorkRate.is_active == True,
            ).order_by(desc(WorkRate.effective_from))
            rate = self.db.scalars(stmt).first()
            if rate is not None:
                return rate

        # 3. Check general work_type rate
        stmt = select(WorkRate.rate).where(
            WorkRate.work_type_id == work_type_id,
            WorkRate.product_id.is_(None),
            WorkRate.product_size_id.is_(None),
            WorkRate.is_active == True,
        ).order_by(desc(WorkRate.effective_from))
        return self.db.scalars(stmt).first()

    def list_rates(self, work_type_id: Optional[uuid.UUID] = None, active_only: bool = False) -> List[WorkRate]:
        stmt = select(WorkRate).order_by(desc(WorkRate.effective_from))
        if work_type_id:
            stmt = stmt.where(WorkRate.work_type_id == work_type_id)
        if active_only:
            stmt = stmt.where(WorkRate.is_active == True)
        return list(self.db.scalars(stmt).all())


class DailyWorkRepository(BaseRepository[DailyWorkEntry]):
    def __init__(self, db: Session):
        super().__init__(DailyWorkEntry, db)

    def get_by_combination(
        self,
        worker_id: uuid.UUID,
        product_id: uuid.UUID,
        product_size_id: uuid.UUID,
        work_type_id: uuid.UUID,
        work_date: date,
    ) -> Optional[DailyWorkEntry]:
        stmt = select(DailyWorkEntry).where(
            DailyWorkEntry.worker_id == worker_id,
            DailyWorkEntry.product_id == product_id,
            DailyWorkEntry.product_size_id == product_size_id,
            DailyWorkEntry.work_type_id == work_type_id,
            DailyWorkEntry.work_date == work_date,
        )
        return self.db.scalars(stmt).first()

    def list_entries(
        self,
        worker_id: Optional[uuid.UUID] = None,
        product_id: Optional[uuid.UUID] = None,
        product_size_id: Optional[uuid.UUID] = None,
        work_type_id: Optional[uuid.UUID] = None,
        work_date: Optional[date] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        entry_method: Optional[EntryMethod] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[DailyWorkEntry]:
        stmt = (
            select(DailyWorkEntry)
            .options(
                joinedload(DailyWorkEntry.worker),
                joinedload(DailyWorkEntry.product),
                joinedload(DailyWorkEntry.product_size),
                joinedload(DailyWorkEntry.work_type),
            )
            .order_by(desc(DailyWorkEntry.work_date), desc(DailyWorkEntry.created_at))
        )
        if worker_id:
            stmt = stmt.where(DailyWorkEntry.worker_id == worker_id)
        if product_id:
            stmt = stmt.where(DailyWorkEntry.product_id == product_id)
        if product_size_id:
            stmt = stmt.where(DailyWorkEntry.product_size_id == product_size_id)
        if work_type_id:
            stmt = stmt.where(DailyWorkEntry.work_type_id == work_type_id)
        if work_date:
            stmt = stmt.where(DailyWorkEntry.work_date == work_date)
        if start_date:
            stmt = stmt.where(DailyWorkEntry.work_date >= start_date)
        if end_date:
            stmt = stmt.where(DailyWorkEntry.work_date <= end_date)
        if entry_method:
            stmt = stmt.where(DailyWorkEntry.entry_method == entry_method)

        stmt = stmt.offset(skip).limit(limit)
        return list(self.db.scalars(stmt).unique().all())


class WorkerPaymentRepository(BaseRepository[WorkerPayment]):
    def __init__(self, db: Session):
        super().__init__(WorkerPayment, db)

    def get_by_payment_number(self, payment_number: str) -> Optional[WorkerPayment]:
        stmt = select(WorkerPayment).where(WorkerPayment.payment_number == payment_number.strip())
        return self.db.scalars(stmt).first()

    def list_by_worker(self, worker_id: uuid.UUID, skip: int = 0, limit: int = 100) -> List[WorkerPayment]:
        stmt = (
            select(WorkerPayment)
            .where(WorkerPayment.worker_id == worker_id)
            .order_by(desc(WorkerPayment.payment_date), desc(WorkerPayment.created_at))
            .offset(skip)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def get_total_paid(self, worker_id: uuid.UUID) -> Decimal:
        stmt = select(func.coalesce(func.sum(WorkerPayment.amount), Decimal("0.00"))).where(
            WorkerPayment.worker_id == worker_id
        )
        return self.db.scalar(stmt) or Decimal("0.00")

    def get_total_earnings(self, worker_id: uuid.UUID) -> Decimal:
        stmt = select(func.coalesce(func.sum(DailyWorkEntry.amount), Decimal("0.00"))).where(
            DailyWorkEntry.worker_id == worker_id
        )
        return self.db.scalar(stmt) or Decimal("0.00")
