import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.daily_work import EntryMethod, PaymentMode
from app.schemas.common import DocumentNumber


# --- Work Rate Schemas ---
class WorkRateBase(BaseModel):
    work_type_id: uuid.UUID
    product_id: Optional[uuid.UUID] = None
    product_size_id: Optional[uuid.UUID] = None
    rate: Decimal = Field(..., gt=0, max_digits=12, decimal_places=4)
    effective_from: date = Field(default_factory=date.today)
    is_active: bool = True


class WorkRateCreate(WorkRateBase):
    pass


class WorkRateUpdate(BaseModel):
    rate: Optional[Decimal] = Field(None, gt=0, max_digits=12, decimal_places=4)
    is_active: Optional[bool] = None


class WorkRateResponse(WorkRateBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OwnRateScope(BaseModel):
    """The product, or one size of it, whose own rates should stop."""
    work_type_id: uuid.UUID
    product_id: uuid.UUID
    product_size_id: Optional[uuid.UUID] = None


class EndedRates(BaseModel):
    ended: int


# --- Daily Work Entries ---
class DailyWorkEntryResponse(BaseModel):
    id: uuid.UUID
    worker_id: uuid.UUID
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    work_type_id: uuid.UUID
    work_date: date
    quantity: Decimal
    unit: str
    applicable_rate: Decimal
    amount: Decimal
    entry_method: EntryMethod
    remarks: Optional[str] = None
    created_by_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    worker_name: Optional[str] = None
    product_name: Optional[str] = None
    size_name: Optional[str] = None
    work_type_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class DailyWorkEntryUpdate(BaseModel):
    quantity: Optional[Decimal] = Field(None, gt=0)
    remarks: Optional[str] = None


# Worker-wise Entry: worker -> product -> size -> multiple operations
class WorkerWiseOperationItem(BaseModel):
    work_type_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    unit: str = "PCS"
    remarks: Optional[str] = None


class WorkerWiseRequest(BaseModel):
    worker_id: uuid.UUID
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    work_date: date
    entries: List[WorkerWiseOperationItem] = Field(..., min_length=1)


# Operation-wise Entry: operation -> product -> size -> multiple workers
class OperationWiseWorkerItem(BaseModel):
    worker_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    unit: str = "PCS"
    remarks: Optional[str] = None


class OperationWiseRequest(BaseModel):
    work_type_id: uuid.UUID
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    work_date: date
    entries: List[OperationWiseWorkerItem] = Field(..., min_length=1)


# --- Worker Payments & Earnings ---
class WorkerPaymentCreate(BaseModel):
    payment_number: DocumentNumber = None
    worker_id: uuid.UUID
    payment_date: date
    amount: Decimal = Field(..., gt=0)
    payment_mode: PaymentMode = PaymentMode.CASH
    reference_number: Optional[str] = None
    remarks: Optional[str] = None


class WorkerPaymentCancel(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]


class WorkerPaymentResponse(BaseModel):
    id: uuid.UUID
    payment_number: str
    worker_id: uuid.UUID
    payment_date: date
    amount: Decimal
    payment_mode: PaymentMode
    reference_number: Optional[str] = None
    remarks: Optional[str] = None
    paid_by_id: uuid.UUID
    paid_by_name: str
    cancelled_at: Optional[datetime] = None
    cancelled_by_name: Optional[str] = None
    cancel_reason: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WorkerOperationEarning(BaseModel):
    work_type_id: uuid.UUID
    work_type_name: str
    total_quantity: Decimal
    total_amount: Decimal


class WageSlip(BaseModel):
    """One month in totals. Balances are what the worker is owed; below zero is an advance."""
    worker_name: str
    phone: Optional[str]
    month: str
    before: Decimal
    earned: Decimal
    paid: Decimal
    balance: Decimal


class WorkerEarningsResponse(BaseModel):
    worker_id: uuid.UUID
    worker_name: str
    total_earnings: Decimal
    total_paid: Decimal
    outstanding_balance: Decimal
    breakdown_by_operation: List[WorkerOperationEarning] = []
