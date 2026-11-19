import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import (
    CheckConstraint,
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


class StockTransactionType(str, enum.Enum):
    OPENING_STOCK = "OPENING_STOCK"
    SEGREGATION_OUTPUT = "SEGREGATION_OUTPUT"
    ISSUE_TO_WORKER = "ISSUE_TO_WORKER"
    RETURN_FROM_WORKER = "RETURN_FROM_WORKER"
    CONSUMPTION = "CONSUMPTION"
    SCRAP = "SCRAP"
    ADJUSTMENT_INCREASE = "ADJUSTMENT_INCREASE"
    ADJUSTMENT_DECREASE = "ADJUSTMENT_DECREASE"


class SegregationStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    CONFIRMED = "CONFIRMED"


class MaterialMovementType(str, enum.Enum):
    RETURN = "RETURN"
    CONSUMPTION = "CONSUMPTION"
    SCRAP = "SCRAP"


class AdjustmentStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


# --- Machine Processing ---
class ProcessingBatch(Base, TimestampMixin):
    __tablename__ = "processing_batches"

    batch_number: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id"),
        nullable=False,
        index=True
    )
    product_size_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("product_sizes.id"),
        nullable=True,
        index=True
    )
    raw_material_input_kg: Mapped[Decimal] = mapped_column(
        Numeric(12, 3),
        nullable=False
    )
    processing_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="COMPLETED", nullable=False)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )

    outputs: Mapped[List["ProcessingOutput"]] = relationship(
        "ProcessingOutput",
        back_populates="batch",
        cascade="all, delete-orphan"
    )


class ProcessingOutput(Base, TimestampMixin):
    __tablename__ = "processing_outputs"

    batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("processing_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    component_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("components.id"),
        nullable=False,
        index=True
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="PCS", nullable=False)
    remarks: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    batch: Mapped["ProcessingBatch"] = relationship("ProcessingBatch", back_populates="outputs")


# --- Segregation ---
class SegregationBatch(Base, TimestampMixin):
    __tablename__ = "segregation_batches"

    batch_number: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    processing_batch_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("processing_batches.id"),
        nullable=True,
        index=True
    )
    segregation_date: Mapped[date] = mapped_column(Date, nullable=False)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )
    status: Mapped[SegregationStatus] = mapped_column(
        Enum(SegregationStatus, native_enum=False),
        default=SegregationStatus.DRAFT,
        nullable=False,
        index=True
    )
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True
    )
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    items: Mapped[List["SegregationItem"]] = relationship(
        "SegregationItem",
        back_populates="batch",
        cascade="all, delete-orphan"
    )


class SegregationItem(Base, TimestampMixin):
    __tablename__ = "segregation_items"

    segregation_batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("segregation_batches.id", ondelete="CASCADE"),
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
    component_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("components.id"),
        nullable=False,
        index=True
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="PCS", nullable=False)
    remarks: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    batch: Mapped["SegregationBatch"] = relationship("SegregationBatch", back_populates="items")


# --- Component Stock & Transaction Ledger ---
class ComponentStock(Base, TimestampMixin):
    __tablename__ = "component_stock"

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
    component_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("components.id"),
        nullable=False,
        index=True
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="PCS", nullable=False)

    __table_args__ = (
        UniqueConstraint("product_id", "product_size_id", "component_id", name="uq_component_stock"),
        CheckConstraint("quantity >= 0", name="chk_stock_non_negative"),
    )


class StockTransaction(Base, TimestampMixin):
    __tablename__ = "stock_transactions"

    transaction_type: Mapped[StockTransactionType] = mapped_column(
        Enum(StockTransactionType, native_enum=False),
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
    component_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("components.id"),
        nullable=False,
        index=True
    )
    # Signed quantity: + for warehouse stock increase, - for warehouse stock decrease
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="PCS", nullable=False)
    reference_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    reference_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    transaction_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


# --- Material Issues & Returns ---
class MaterialIssue(Base, TimestampMixin):
    __tablename__ = "material_issues"

    issue_number: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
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
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    product: Mapped["Product"] = relationship("Product")
    product_size: Mapped["ProductSize"] = relationship("ProductSize")
    items: Mapped[List["MaterialIssueItem"]] = relationship(
        "MaterialIssueItem",
        back_populates="issue",
        cascade="all, delete-orphan"
    )
    returns: Mapped[List["MaterialReturn"]] = relationship(
        "MaterialReturn",
        back_populates="issue"
    )


class MaterialIssueItem(Base, TimestampMixin):
    __tablename__ = "material_issue_items"

    material_issue_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_issues.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    component_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("components.id"),
        nullable=False,
        index=True
    )
    quantity_issued: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    quantity_returned: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"), nullable=False)
    quantity_consumed: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"), nullable=False)
    quantity_scrapped: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="PCS", nullable=False)

    issue: Mapped["MaterialIssue"] = relationship("MaterialIssue", back_populates="items")

    __table_args__ = (
        CheckConstraint(
            "quantity_returned + quantity_consumed + quantity_scrapped <= quantity_issued",
            name="chk_issue_item_limits"
        ),
    )

    @property
    def outstanding_quantity(self) -> Decimal:
        return self.quantity_issued - self.quantity_returned - self.quantity_consumed - self.quantity_scrapped


class MaterialReturn(Base, TimestampMixin):
    __tablename__ = "material_returns"

    return_number: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    material_issue_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_issues.id"),
        nullable=False,
        index=True
    )
    return_date: Mapped[date] = mapped_column(Date, nullable=False)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    issue: Mapped["MaterialIssue"] = relationship("MaterialIssue", back_populates="returns")
    items: Mapped[List["MaterialReturnItem"]] = relationship(
        "MaterialReturnItem",
        back_populates="return_batch",
        cascade="all, delete-orphan"
    )


class MaterialReturnItem(Base, TimestampMixin):
    __tablename__ = "material_return_items"

    material_return_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_returns.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    material_issue_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_issue_items.id"),
        nullable=False,
        index=True
    )
    movement_type: Mapped[MaterialMovementType] = mapped_column(
        Enum(MaterialMovementType, native_enum=False),
        nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="PCS", nullable=False)
    remarks: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    return_batch: Mapped["MaterialReturn"] = relationship("MaterialReturn", back_populates="items")


# --- Stock Adjustments ---
class StockAdjustment(Base, TimestampMixin):
    __tablename__ = "stock_adjustments"

    adjustment_number: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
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
    component_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("components.id"),
        nullable=False,
        index=True
    )
    system_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    physical_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    difference: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    requested_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )
    approved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True
    )
    status: Mapped[AdjustmentStatus] = mapped_column(
        Enum(AdjustmentStatus, native_enum=False),
        default=AdjustmentStatus.PENDING,
        nullable=False,
        index=True
    )
    actioned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
