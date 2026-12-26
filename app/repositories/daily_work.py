import uuid
from datetime import date
from decimal import Decimal
from typing import Collection, Dict, List, Optional
from sqlalchemy import and_, desc, func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.models.daily_work import DailyWorkEntry, EntryMethod, WorkRate, WorkerPayment
from app.repositories.base import BaseRepository


class WorkRateRepository(BaseRepository[WorkRate]):
    def __init__(self, db: Session):
        super().__init__(WorkRate, db)

    def get_applicable_rates(
        self,
        work_type_ids: Collection[uuid.UUID],
        on_date: date,
        product_id: Optional[uuid.UUID] = None,
        product_size_id: Optional[uuid.UUID] = None,
    ) -> Dict[uuid.UUID, Decimal]:
        """Rate per work type in effect on a date: the size's own, else the product's, else the general one."""
        scopes = [and_(WorkRate.product_id.is_(None), WorkRate.product_size_id.is_(None))]
        if product_id:
            scopes.append(and_(WorkRate.product_id == product_id, WorkRate.product_size_id.is_(None)))
            if product_size_id:
                scopes.append(
                    and_(WorkRate.product_id == product_id, WorkRate.product_size_id == product_size_id)
                )
        stmt = (
            select(WorkRate.work_type_id, WorkRate.rate)
            .where(
                WorkRate.work_type_id.in_(work_type_ids),
                WorkRate.is_active == True,
                WorkRate.effective_from <= on_date,
                or_(*scopes),
            )
            .order_by(
                # Most specific first, then newest
                WorkRate.product_size_id.is_(None),
                WorkRate.product_id.is_(None),
                desc(WorkRate.effective_from),
                desc(WorkRate.created_at),
            )
        )
        rates: Dict[uuid.UUID, Decimal] = {}
        for work_type_id, rate in self.db.execute(stmt):
            rates.setdefault(work_type_id, rate)
        return rates

    def end_own_rates(
        self, work_type_id: uuid.UUID, product_id: uuid.UUID, product_size_id: Optional[uuid.UUID]
    ) -> int:
        """Switch off every rate of exactly this product or size, so an older one cannot come back."""
        ended = self.db.execute(
            update(WorkRate)
            .where(
                WorkRate.work_type_id == work_type_id,
                WorkRate.product_id == product_id,
                WorkRate.product_size_id == product_size_id,
                WorkRate.is_active == True,
            )
            .values(is_active=False)
        ).rowcount
        self.db.commit()
        return ended

    def list_rates(self, work_type_id: Optional[uuid.UUID] = None, active_only: bool = False) -> List[WorkRate]:
        stmt = select(WorkRate).order_by(desc(WorkRate.effective_from), desc(WorkRate.created_at))
        if work_type_id:
            stmt = stmt.where(WorkRate.work_type_id == work_type_id)
        if active_only:
            stmt = stmt.where(WorkRate.is_active == True)
        return list(self.db.scalars(stmt).all())


class DailyWorkRepository(BaseRepository[DailyWorkEntry]):
    def __init__(self, db: Session):
        super().__init__(DailyWorkEntry, db)

    def list_existing(
        self,
        worker_ids: Collection[uuid.UUID],
        work_type_ids: Collection[uuid.UUID],
        product_id: uuid.UUID,
        product_size_id: uuid.UUID,
        work_date: date,
    ) -> List[DailyWorkEntry]:
        stmt = select(DailyWorkEntry).where(
            DailyWorkEntry.worker_id.in_(worker_ids),
            DailyWorkEntry.work_type_id.in_(work_type_ids),
            DailyWorkEntry.product_id == product_id,
            DailyWorkEntry.product_size_id == product_size_id,
            DailyWorkEntry.work_date == work_date,
        )
        return list(self.db.scalars(stmt).all())

    def get_many_with_names(self, ids: Collection[uuid.UUID]) -> List[DailyWorkEntry]:
        """Entries in the order of the given ids, with everything a response needs."""
        stmt = select(DailyWorkEntry).options(*self._with_names()).where(DailyWorkEntry.id.in_(ids))
        found = {entry.id: entry for entry in self.db.scalars(stmt)}
        return [found[id] for id in ids]

    @staticmethod
    def _with_names():
        return (
            joinedload(DailyWorkEntry.worker),
            joinedload(DailyWorkEntry.product),
            joinedload(DailyWorkEntry.product_size),
            joinedload(DailyWorkEntry.work_type),
        )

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
            .options(*self._with_names())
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

    def list_by_worker(self, worker_id: uuid.UUID, skip: int = 0, limit: int = 100) -> List[WorkerPayment]:
        stmt = (
            select(WorkerPayment)
            .options(joinedload(WorkerPayment.paid_by), joinedload(WorkerPayment.cancelled_by))
            .where(WorkerPayment.worker_id == worker_id)
            .order_by(desc(WorkerPayment.payment_date), desc(WorkerPayment.created_at))
            .offset(skip)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def get_total_paid(self, worker_id: uuid.UUID, before: Optional[date] = None) -> Decimal:
        stmt = select(func.coalesce(func.sum(WorkerPayment.amount), Decimal("0.00"))).where(
            WorkerPayment.worker_id == worker_id, WorkerPayment.cancelled_at.is_(None)
        )
        if before:
            stmt = stmt.where(WorkerPayment.payment_date < before)
        return self.db.scalar(stmt) or Decimal("0.00")

    def get_total_earnings(self, worker_id: uuid.UUID, before: Optional[date] = None) -> Decimal:
        stmt = select(func.coalesce(func.sum(DailyWorkEntry.amount), Decimal("0.00"))).where(
            DailyWorkEntry.worker_id == worker_id
        )
        if before:
            stmt = stmt.where(DailyWorkEntry.work_date < before)
        return self.db.scalar(stmt) or Decimal("0.00")
