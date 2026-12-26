import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class EntryMethod(str, enum.Enum):
    WORKER_WISE = "WORKER_WISE"
    OPERATION_WISE = "OPERATION_WISE"


class PaymentMode(str, enum.Enum):
    CASH = "CASH"
    BANK_TRANSFER = "BANK_TRANSFER"
    UPI = "UPI"
    CHEQUE = "CHEQUE"


class DailyWorkEntry(Base, TimestampMixin):
    __tablename__ = "daily_work_entries"

    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workers.id"),
        nullable=False,
        index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id"),
        nullable=False,
        index=True
    )
    product_size_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("product_sizes.id"),
        nullable=False,
        index=True
    )
    work_type_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("work_types.id"),
        nullable=False,
        index=True
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="PCS", nullable=False)
    applicable_rate: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    entry_method: Mapped[EntryMethod] = mapped_column(
        Enum(EntryMethod, native_enum=False),
        nullable=False
    )
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )

    # Relationships
    worker = relationship("Worker")
    product = relationship("Product")
    product_size = relationship("ProductSize")
    work_type = relationship("WorkType")
    created_by = relationship("User")

    __table_args__ = (
        UniqueConstraint(
            "worker_id",
            "product_id",
            "product_size_id",
            "work_type_id",
            "work_date",
            name="uq_worker_work_date_operation"
        ),
    )


class WorkRate(Base, TimestampMixin):
    __tablename__ = "work_rates"

    work_type_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("work_types.id"),
        nullable=False,
        index=True
    )
    # Optional product or product size specific rate overrides
    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id"),
        nullable=True,
        index=True
    )
    product_size_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("product_sizes.id"),
        nullable=True,
        index=True
    )
    rate: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, default=date.today, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    work_type = relationship("WorkType")
    product = relationship("Product")
    product_size = relationship("ProductSize")


class WorkerPayment(Base, TimestampMixin):
    __tablename__ = "worker_payments"

    payment_number: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workers.id"),
        nullable=False,
        index=True
    )
    payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_mode: Mapped[PaymentMode] = mapped_column(
        Enum(PaymentMode, native_enum=False),
        default=PaymentMode.CASH,
        nullable=False
    )
    reference_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    paid_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )

    # A wrong payment is cancelled and kept. It counts in no total
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True
    )
    cancel_reason: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    worker = relationship("Worker")
    paid_by = relationship("User", foreign_keys=[paid_by_id])
    cancelled_by = relationship("User", foreign_keys=[cancelled_by_id])

    @property
    def paid_by_name(self) -> str:
        return self.paid_by.full_name

    @property
    def cancelled_by_name(self) -> Optional[str]:
        return self.cancelled_by.full_name if self.cancelled_by else None
