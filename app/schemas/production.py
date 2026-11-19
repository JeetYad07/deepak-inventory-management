import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.models.production import ProductionBatchStatus


# --- Quality Record Schemas ---
class QualityCheckCreate(BaseModel):
    inspection_date: date = Field(default_factory=date.today)
    accepted_quantity: Decimal = Field(..., ge=0)
    rejected_quantity: Decimal = Field(default=Decimal("0.000"), ge=0)
    pending_inspection_quantity: Decimal = Field(default=Decimal("0.000"), ge=0)
    rework_quantity: Decimal = Field(default=Decimal("0.000"), ge=0)
    remarks: Optional[str] = None


class QualityRecordResponse(BaseModel):
    id: uuid.UUID
    production_batch_id: uuid.UUID
    inspection_date: date
    inspector_id: uuid.UUID
    accepted_quantity: Decimal
    rejected_quantity: Decimal
    pending_inspection_quantity: Decimal
    rework_quantity: Decimal
    remarks: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- Production Batch Schemas ---
class ProductionBatchCreate(BaseModel):
    batch_number: str = Field(..., min_length=1, max_length=100)
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    production_date: date
    total_produced_quantity: Decimal = Field(..., gt=0)
    remarks: Optional[str] = None


class ProductionBatchResponse(BaseModel):
    id: uuid.UUID
    batch_number: str
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    production_date: date
    total_produced_quantity: Decimal
    supervisor_id: uuid.UUID
    status: ProductionBatchStatus
    remarks: Optional[str] = None
    created_at: datetime

    product_name: Optional[str] = None
    size_name: Optional[str] = None
    quality_records: List[QualityRecordResponse] = []

    model_config = ConfigDict(from_attributes=True)


# --- Packing Record Schemas ---
class PackingRecordCreate(BaseModel):
    packing_number: str = Field(..., min_length=1, max_length=100)
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    production_batch_id: Optional[uuid.UUID] = None
    number_of_bags: int = Field(..., gt=0)
    weight_per_bag_kg: Decimal = Field(..., gt=0)
    total_packed_weight_kg: Optional[Decimal] = None
    packing_date: date = Field(default_factory=date.today)
    remarks: Optional[str] = None


class PackingRecordResponse(BaseModel):
    id: uuid.UUID
    packing_number: str
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    production_batch_id: Optional[uuid.UUID] = None
    number_of_bags: int
    weight_per_bag_kg: Decimal
    total_packed_weight_kg: Decimal
    packing_date: date
    supervisor_id: uuid.UUID
    remarks: Optional[str] = None
    created_at: datetime

    product_name: Optional[str] = None
    size_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
