import enum
import uuid
from datetime import date
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import (
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class ProductionBatchStatus(str, enum.Enum):
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_QC = "PENDING_QC"
    QC_COMPLETED = "QC_COMPLETED"


class ProductionBatch(Base, TimestampMixin):
    __tablename__ = "production_batches"

    batch_number: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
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
    production_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    total_produced_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )
    status: Mapped[ProductionBatchStatus] = mapped_column(
        Enum(ProductionBatchStatus, native_enum=False),
        default=ProductionBatchStatus.PENDING_QC,
        nullable=False
    )
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    product = relationship("Product")
    product_size = relationship("ProductSize")
    supervisor = relationship("User")
    quality_records: Mapped[List["QualityRecord"]] = relationship(
        "QualityRecord",
        back_populates="production_batch",
        cascade="all, delete-orphan"
    )
    packing_records: Mapped[List["PackingRecord"]] = relationship(
        "PackingRecord",
        back_populates="production_batch"
    )


class QualityRecord(Base, TimestampMixin):
    __tablename__ = "quality_records"

    production_batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("production_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    inspection_date: Mapped[date] = mapped_column(Date, nullable=False)
    inspector_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )
    accepted_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    rejected_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"), nullable=False)
    pending_inspection_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"), nullable=False)
    rework_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"), nullable=False)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    production_batch: Mapped["ProductionBatch"] = relationship("ProductionBatch", back_populates="quality_records")
    inspector = relationship("User")

    __table_args__ = (
        CheckConstraint(
            "accepted_quantity >= 0 AND rejected_quantity >= 0 AND pending_inspection_quantity >= 0 AND rework_quantity >= 0",
            name="chk_quality_quantities_non_negative"
        ),
    )


class PackingRecord(Base, TimestampMixin):
    __tablename__ = "packing_records"

    packing_number: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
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
    production_batch_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("production_batches.id"),
        nullable=True,
        index=True
    )
    number_of_bags: Mapped[int] = mapped_column(Integer, nullable=False)
    weight_per_bag_kg: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    total_packed_weight_kg: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    packing_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    product = relationship("Product")
    product_size = relationship("ProductSize")
    production_batch = relationship("ProductionBatch", back_populates="packing_records")
    supervisor = relationship("User")
