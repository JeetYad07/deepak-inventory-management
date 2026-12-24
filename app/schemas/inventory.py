import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.models.inventory import (
    AdjustmentStatus,
    MaterialMovementType,
    SegregationStatus,
    StockTransactionType,
)
from app.schemas.common import DocumentNumber


# --- Machine Processing Schemas ---
class ProcessingOutputCreate(BaseModel):
    component_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    unit: str = "PCS"
    remarks: Optional[str] = None


class ProcessingOutputResponse(BaseModel):
    id: uuid.UUID
    component_id: uuid.UUID
    quantity: Decimal
    unit: str
    remarks: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ProcessingBatchCreate(BaseModel):
    batch_number: DocumentNumber = None
    product_id: uuid.UUID
    product_size_id: Optional[uuid.UUID] = None
    raw_material_input_kg: Decimal = Field(..., gt=0)
    processing_date: date
    remarks: Optional[str] = None
    outputs: List[ProcessingOutputCreate] = []


class ProcessingBatchResponse(BaseModel):
    id: uuid.UUID
    batch_number: str
    product_id: uuid.UUID
    product_size_id: Optional[uuid.UUID] = None
    raw_material_input_kg: Decimal
    processing_date: date
    status: str
    remarks: Optional[str] = None
    created_by_id: uuid.UUID
    created_at: datetime
    outputs: List[ProcessingOutputResponse] = []

    model_config = ConfigDict(from_attributes=True)


# --- Segregation Schemas ---
class SegregationItemCreate(BaseModel):
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    component_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    unit: Optional[str] = None  # defaults to the unit already in use
    remarks: Optional[str] = None


class SegregationItemResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    component_id: uuid.UUID
    quantity: Decimal
    unit: str
    remarks: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class SegregationBatchCreate(BaseModel):
    batch_number: DocumentNumber = None
    processing_batch_id: Optional[uuid.UUID] = None
    segregation_date: date
    remarks: Optional[str] = None
    items: List[SegregationItemCreate] = Field(..., min_length=1)


class SegregationBatchResponse(BaseModel):
    id: uuid.UUID
    batch_number: str
    processing_batch_id: Optional[uuid.UUID] = None
    segregation_date: date
    supervisor_id: uuid.UUID
    status: SegregationStatus
    confirmed_at: Optional[datetime] = None
    confirmed_by_id: Optional[uuid.UUID] = None
    remarks: Optional[str] = None
    created_at: datetime
    items: List[SegregationItemResponse] = []

    model_config = ConfigDict(from_attributes=True)


# --- Stock & Inventory Schemas ---
class ComponentStockResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    component_id: uuid.UUID
    quantity: Decimal
    unit: str
    product_name: Optional[str] = None
    size_name: Optional[str] = None
    component_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class StockTransactionResponse(BaseModel):
    id: uuid.UUID
    transaction_type: StockTransactionType
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    component_id: uuid.UUID
    quantity: Decimal
    balance_after: Decimal
    unit: str
    reference_type: str
    reference_id: uuid.UUID
    transaction_date: datetime
    created_by_id: uuid.UUID
    remarks: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# --- Material Issue Schemas ---
class MaterialIssueItemCreate(BaseModel):
    component_id: uuid.UUID
    quantity_issued: Decimal = Field(..., gt=0)
    unit: Optional[str] = None  # defaults to the unit already in use


class MaterialIssueItemResponse(BaseModel):
    id: uuid.UUID
    component_id: uuid.UUID
    quantity_issued: Decimal
    quantity_returned: Decimal
    quantity_consumed: Decimal
    quantity_scrapped: Decimal
    outstanding_quantity: Decimal
    unit: str

    model_config = ConfigDict(from_attributes=True)


class MaterialIssueCreate(BaseModel):
    issue_number: DocumentNumber = None
    worker_id: uuid.UUID
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    issue_date: date
    remarks: Optional[str] = None
    items: List[MaterialIssueItemCreate] = Field(..., min_length=1)


class MaterialIssueResponse(BaseModel):
    id: uuid.UUID
    issue_number: str
    worker_id: uuid.UUID
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    issue_date: date
    supervisor_id: uuid.UUID
    remarks: Optional[str] = None
    created_at: datetime
    items: List[MaterialIssueItemResponse] = []

    model_config = ConfigDict(from_attributes=True)


# --- Material Return Schemas ---
class MaterialReturnItemCreate(BaseModel):
    material_issue_item_id: uuid.UUID
    movement_type: MaterialMovementType
    quantity: Decimal = Field(..., gt=0)
    unit: Optional[str] = None  # defaults to the unit already in use
    remarks: Optional[str] = None


class MaterialReturnItemResponse(BaseModel):
    id: uuid.UUID
    material_issue_item_id: uuid.UUID
    movement_type: MaterialMovementType
    quantity: Decimal
    unit: str
    remarks: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class MaterialReturnCreate(BaseModel):
    return_number: DocumentNumber = None
    return_date: date
    remarks: Optional[str] = None
    items: List[MaterialReturnItemCreate] = Field(..., min_length=1)


class MaterialReturnResponse(BaseModel):
    id: uuid.UUID
    return_number: str
    material_issue_id: uuid.UUID
    return_date: date
    supervisor_id: uuid.UUID
    remarks: Optional[str] = None
    created_at: datetime
    items: List[MaterialReturnItemResponse] = []

    model_config = ConfigDict(from_attributes=True)


# --- Worker Material Balance ---
class WorkerBalanceItem(BaseModel):
    material_issue_id: uuid.UUID
    material_issue_item_id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    product_size_id: uuid.UUID
    size_name: str
    component_id: uuid.UUID
    component_name: str
    issued: Decimal
    returned: Decimal
    consumed: Decimal
    scrapped: Decimal
    outstanding: Decimal
    unit: str


class WorkerMaterialBalanceResponse(BaseModel):
    worker_id: uuid.UUID
    worker_name: str
    total_outstanding_items: int
    items: List[WorkerBalanceItem]


# --- Stock Adjustment Schemas ---
class StockAdjustmentCreate(BaseModel):
    adjustment_number: DocumentNumber = None
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    component_id: uuid.UUID
    physical_quantity: Decimal = Field(..., ge=0)
    reason: str = Field(..., min_length=3)


class StockAdjustmentResponse(BaseModel):
    id: uuid.UUID
    adjustment_number: str
    product_id: uuid.UUID
    product_size_id: uuid.UUID
    component_id: uuid.UUID
    system_quantity: Decimal
    physical_quantity: Decimal
    difference: Decimal
    reason: str
    requested_by_id: uuid.UUID
    approved_by_id: Optional[uuid.UUID] = None
    status: AdjustmentStatus
    actioned_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StockAdjustmentAction(BaseModel):
    remarks: Optional[str] = None
