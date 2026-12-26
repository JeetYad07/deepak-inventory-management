import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.daily_work import (
    DailyWorkEntry,
    EntryMethod,
    WorkRate,
    WorkerPayment,
)
from app.models.master_data import Product, ProductSize, WorkType, Worker, WorkerStatus
from app.models.user import User
from app.repositories.daily_work import (
    DailyWorkRepository,
    WorkRateRepository,
    WorkerPaymentRepository,
)
from app.schemas.daily_work import (
    DailyWorkEntryResponse,
    DailyWorkEntryUpdate,
    OperationWiseRequest,
    EndedRates,
    OwnRateScope,
    WageSlip,
    WorkRateCreate,
    WorkRateUpdate,
    WorkerEarningsResponse,
    WorkerOperationEarning,
    WorkerPaymentCreate,
    WorkerWiseRequest,
)
from app.services.numbering import assign_number


class DailyWorkService:
    def __init__(self, db: Session):
        self.db = db
        self.work_repo = DailyWorkRepository(db)
        self.rate_repo = WorkRateRepository(db)
        self.payment_repo = WorkerPaymentRepository(db)

    # =========================================================================
    # Work Rates
    # =========================================================================
    def create_work_rate(self, data: WorkRateCreate) -> WorkRate:
        wt = self.db.get(WorkType, data.work_type_id)
        if not wt:
            raise HTTPException(status_code=404, detail="Work type not found.")
        if data.product_id:
            prod = self.db.get(Product, data.product_id)
            if not prod:
                raise HTTPException(status_code=404, detail="Product not found.")
        if data.product_size_id:
            size = self.db.get(ProductSize, data.product_size_id)
            if not size or size.product_id != data.product_id:
                raise HTTPException(status_code=404, detail="Product size not found.")

        rate = WorkRate(
            work_type_id=data.work_type_id,
            product_id=data.product_id,
            product_size_id=data.product_size_id,
            rate=data.rate,
            effective_from=data.effective_from,
            is_active=data.is_active,
        )
        return self.rate_repo.create(rate)

    def update_work_rate(self, rate_id: uuid.UUID, data: WorkRateUpdate) -> WorkRate:
        rate = self.rate_repo.get(rate_id)
        if not rate:
            raise HTTPException(status_code=404, detail="Work rate not found.")
        update_data = data.model_dump(exclude_unset=True)
        return self.rate_repo.update(rate, update_data)

    def end_own_rates(self, data: OwnRateScope) -> EndedRates:
        return EndedRates(ended=self.rate_repo.end_own_rates(**data.model_dump()))

    def list_work_rates(self, work_type_id: Optional[uuid.UUID] = None, active_only: bool = False) -> List[WorkRate]:
        return self.rate_repo.list_rates(work_type_id=work_type_id, active_only=active_only)

    # =========================================================================
    # Daily Work Entries
    # =========================================================================
    @staticmethod
    def _reject_repeats(ids: List[uuid.UUID], label: str) -> None:
        if len(set(ids)) != len(ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"The same {label} appears more than once in this request."
            )

    @staticmethod
    def _require_active(work_type: WorkType) -> None:
        if not work_type.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot record work for inactive operation '{work_type.name}'."
            )

    def _load_by_id(self, model, ids: List[uuid.UUID]) -> dict:
        return {row.id: row for row in self.db.scalars(select(model).where(model.id.in_(ids)))}

    def _save_entries(self, entries: List[DailyWorkEntry]) -> List[DailyWorkEntryResponse]:
        self.db.flush()
        ids = [entry.id for entry in entries]
        self.db.commit()
        return [self._to_response_dto(e) for e in self.work_repo.get_many_with_names(ids)]

    def record_worker_wise(self, data: WorkerWiseRequest, created_by_id: uuid.UUID) -> List[DailyWorkEntryResponse]:
        worker = self.db.get(Worker, data.worker_id)
        if not worker:
            raise HTTPException(status_code=404, detail="Worker not found.")
        if worker.status != WorkerStatus.ACTIVE:
            raise HTTPException(status_code=400, detail="Cannot record work for an inactive worker.")

        product = self.db.get(Product, data.product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Product not found.")
        size = self.db.get(ProductSize, data.product_size_id)
        if not size or size.product_id != data.product_id:
            raise HTTPException(status_code=400, detail="Invalid product size for this product.")

        self._reject_repeats([op.work_type_id for op in data.entries], "operation")

        # Loaded together, so the number of queries does not grow with the number of operations
        work_type_ids = [op.work_type_id for op in data.entries]
        work_types = self._load_by_id(WorkType, work_type_ids)
        already_recorded = {
            e.work_type_id
            for e in self.work_repo.list_existing(
                [data.worker_id], work_type_ids, data.product_id, data.product_size_id, data.work_date
            )
        }
        rates = self.rate_repo.get_applicable_rates(
            work_type_ids, data.work_date, data.product_id, data.product_size_id
        )

        created_entries: List[DailyWorkEntry] = []
        for op in data.entries:
            wt = work_types.get(op.work_type_id)
            if not wt:
                raise HTTPException(status_code=404, detail=f"Work type {op.work_type_id} not found.")
            self._require_active(wt)

            # Duplicate protection
            if wt.id in already_recorded:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Work entry already exists for worker '{worker.name}' on {data.work_date} for operation '{wt.name}'."
                )

            # Applicable rate lookup
            applicable_rate = rates.get(wt.id)
            if applicable_rate is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"No active work rate for operation '{wt.name}' in effect on {data.work_date}."
                )

            amount = op.quantity * applicable_rate
            entry = DailyWorkEntry(
                worker_id=data.worker_id,
                product_id=data.product_id,
                product_size_id=data.product_size_id,
                work_type_id=op.work_type_id,
                work_date=data.work_date,
                quantity=op.quantity,
                unit=op.unit.upper(),
                applicable_rate=applicable_rate,
                amount=amount,
                entry_method=EntryMethod.WORKER_WISE,
                remarks=op.remarks,
                created_by_id=created_by_id,
            )
            self.db.add(entry)
            created_entries.append(entry)

        return self._save_entries(created_entries)

    def record_operation_wise(self, data: OperationWiseRequest, created_by_id: uuid.UUID) -> List[DailyWorkEntryResponse]:
        wt = self.db.get(WorkType, data.work_type_id)
        if not wt:
            raise HTTPException(status_code=404, detail="Work type not found.")
        self._require_active(wt)

        product = self.db.get(Product, data.product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Product not found.")
        size = self.db.get(ProductSize, data.product_size_id)
        if not size or size.product_id != data.product_id:
            raise HTTPException(status_code=400, detail="Invalid product size for this product.")

        applicable_rate = self.rate_repo.get_applicable_rates(
            [data.work_type_id], data.work_date, data.product_id, data.product_size_id
        ).get(data.work_type_id)
        if applicable_rate is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No active work rate for operation '{wt.name}' in effect on {data.work_date}."
            )

        self._reject_repeats([item.worker_id for item in data.entries], "worker")

        # Loaded together, so the number of queries does not grow with the number of workers
        worker_ids = [item.worker_id for item in data.entries]
        workers = self._load_by_id(Worker, worker_ids)
        already_recorded = {
            e.worker_id
            for e in self.work_repo.list_existing(
                worker_ids, [data.work_type_id], data.product_id, data.product_size_id, data.work_date
            )
        }

        created_entries: List[DailyWorkEntry] = []
        for w_item in data.entries:
            worker = workers.get(w_item.worker_id)
            if not worker:
                raise HTTPException(status_code=404, detail=f"Worker {w_item.worker_id} not found.")
            if worker.status != WorkerStatus.ACTIVE:
                raise HTTPException(status_code=400, detail=f"Cannot record work for inactive worker '{worker.name}'.")

            # Duplicate protection
            if worker.id in already_recorded:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Work entry already exists for worker '{worker.name}' on {data.work_date} for operation '{wt.name}'."
                )

            amount = w_item.quantity * applicable_rate
            entry = DailyWorkEntry(
                worker_id=w_item.worker_id,
                product_id=data.product_id,
                product_size_id=data.product_size_id,
                work_type_id=data.work_type_id,
                work_date=data.work_date,
                quantity=w_item.quantity,
                unit=w_item.unit.upper(),
                applicable_rate=applicable_rate,
                amount=amount,
                entry_method=EntryMethod.OPERATION_WISE,
                remarks=w_item.remarks,
                created_by_id=created_by_id,
            )
            self.db.add(entry)
            created_entries.append(entry)

        return self._save_entries(created_entries)

    def get_entry(self, entry_id: uuid.UUID) -> DailyWorkEntryResponse:
        entry = self.work_repo.get(entry_id)
        if not entry:
            raise HTTPException(status_code=404, detail="Daily work entry not found.")
        return self._to_response_dto(entry)

    def update_entry(self, entry_id: uuid.UUID, data: DailyWorkEntryUpdate) -> DailyWorkEntryResponse:
        entry = self.work_repo.get(entry_id)
        if not entry:
            raise HTTPException(status_code=404, detail="Daily work entry not found.")

        if data.quantity is not None:
            entry.quantity = data.quantity
            # Maintain historical rate, recalculate amount
            entry.amount = data.quantity * entry.applicable_rate

        if data.remarks is not None:
            entry.remarks = data.remarks

        self.db.commit()
        self.db.refresh(entry)
        return self._to_response_dto(entry)

    def list_entries(self, **kwargs) -> List[DailyWorkEntryResponse]:
        entries = self.work_repo.list_entries(**kwargs)
        return [self._to_response_dto(e) for e in entries]

    # =========================================================================
    # Worker Payments & Earnings
    # =========================================================================
    def record_payment(self, data: WorkerPaymentCreate, paid_by_id: uuid.UUID) -> WorkerPayment:
        worker = self.db.get(Worker, data.worker_id)
        if not worker:
            raise HTTPException(status_code=404, detail="Worker not found.")

        number = assign_number(
            self.db, WorkerPayment.payment_number, "PAY", data.payment_date, data.payment_number, "Payment with number"
        )

        payment = WorkerPayment(
            payment_number=number,
            worker_id=data.worker_id,
            payment_date=data.payment_date,
            amount=data.amount,
            payment_mode=data.payment_mode,
            reference_number=data.reference_number,
            remarks=data.remarks,
            paid_by_id=paid_by_id,
        )
        return self.payment_repo.create(payment)

    def cancel_payment(self, payment_id: uuid.UUID, reason: str, cancelled_by_id: uuid.UUID) -> WorkerPayment:
        payment = self.payment_repo.get_for_update(payment_id)
        if not payment:
            raise HTTPException(status_code=404, detail="Payment not found.")
        if payment.cancelled_at:
            raise HTTPException(status_code=409, detail="This payment is already cancelled.")
        payment.cancelled_at = datetime.now(timezone.utc)
        payment.cancelled_by_id = cancelled_by_id
        payment.cancel_reason = reason
        self.db.commit()
        self.db.refresh(payment)
        return payment

    def list_payments(self, worker_id: uuid.UUID, skip: int = 0, limit: int = 100) -> List[WorkerPayment]:
        return self.payment_repo.list_by_worker(worker_id, skip=skip, limit=limit)

    def wage_slip(self, worker_id: uuid.UUID, month: str) -> WageSlip:
        worker = self.db.get(Worker, worker_id)
        if not worker:
            raise HTTPException(status_code=404, detail="Worker not found.")
        start = date.fromisoformat(f"{month}-01")
        end = (start + timedelta(days=31)).replace(day=1)
        earned_before, earned = (self.payment_repo.get_total_earnings(worker_id, before=day) for day in (start, end))
        paid_before, paid = (self.payment_repo.get_total_paid(worker_id, before=day) for day in (start, end))
        return WageSlip(
            worker_name=worker.name,
            phone=worker.phone,
            month=month,
            before=earned_before - paid_before,
            earned=earned - earned_before,
            paid=paid - paid_before,
            balance=earned - paid,
        )

    def get_worker_earnings(self, worker_id: uuid.UUID) -> WorkerEarningsResponse:
        worker = self.db.get(Worker, worker_id)
        if not worker:
            raise HTTPException(status_code=404, detail="Worker not found.")

        total_earnings = self.payment_repo.get_total_earnings(worker_id)
        total_paid = self.payment_repo.get_total_paid(worker_id)
        balance = total_earnings - total_paid

        # Operation-wise breakdown
        stmt = (
            select(
                WorkType.id.label("work_type_id"),
                WorkType.name.label("work_type_name"),
                func.coalesce(func.sum(DailyWorkEntry.quantity), Decimal("0.000")).label("total_quantity"),
                func.coalesce(func.sum(DailyWorkEntry.amount), Decimal("0.00")).label("total_amount"),
            )
            .join(DailyWorkEntry, WorkType.id == DailyWorkEntry.work_type_id)
            .where(DailyWorkEntry.worker_id == worker_id)
            .group_by(WorkType.id, WorkType.name)
            .order_by(WorkType.name)
        )
        rows = self.db.execute(stmt).all()
        breakdown = [
            WorkerOperationEarning(
                work_type_id=r.work_type_id,
                work_type_name=r.work_type_name,
                total_quantity=r.total_quantity,
                total_amount=r.total_amount,
            )
            for r in rows
        ]

        return WorkerEarningsResponse(
            worker_id=worker.id,
            worker_name=worker.name,
            total_earnings=total_earnings,
            total_paid=total_paid,
            outstanding_balance=balance,
            breakdown_by_operation=breakdown,
        )

    def _to_response_dto(self, entry: DailyWorkEntry) -> DailyWorkEntryResponse:
        worker = self.db.get(Worker, entry.worker_id)
        prod = self.db.get(Product, entry.product_id)
        size = self.db.get(ProductSize, entry.product_size_id)
        wt = self.db.get(WorkType, entry.work_type_id)

        return DailyWorkEntryResponse(
            id=entry.id,
            worker_id=entry.worker_id,
            product_id=entry.product_id,
            product_size_id=entry.product_size_id,
            work_type_id=entry.work_type_id,
            work_date=entry.work_date,
            quantity=entry.quantity,
            unit=entry.unit,
            applicable_rate=entry.applicable_rate,
            amount=entry.amount,
            entry_method=entry.entry_method,
            remarks=entry.remarks,
            created_by_id=entry.created_by_id,
            created_at=entry.created_at,
            updated_at=entry.updated_at,
            worker_name=worker.name if worker else None,
            product_name=prod.name if prod else None,
            size_name=size.size_name if size else None,
            work_type_name=wt.name if wt else None,
        )
