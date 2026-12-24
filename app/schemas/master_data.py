import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.models.master_data import WorkerStatus


# --- Product Size Schemas ---
class ProductSizeBase(BaseModel):
    size_name: str = Field(..., min_length=1, max_length=50)
    is_active: bool = True
    piece_weight_grams: Optional[Decimal] = Field(None, gt=0, max_digits=10, decimal_places=3)


class ProductSizeCreate(ProductSizeBase):
    pass


class ProductSizeUpdate(BaseModel):
    size_name: Optional[str] = Field(None, min_length=1, max_length=50)
    is_active: Optional[bool] = None
    piece_weight_grams: Optional[Decimal] = Field(None, gt=0, max_digits=10, decimal_places=3)


class ProductSizeResponse(ProductSizeBase):
    id: uuid.UUID
    product_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- Product Schemas ---
class ProductBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    is_active: bool = True


class ProductCreate(ProductBase):
    initial_sizes: Optional[List[str]] = None


class ProductUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class ProductResponse(ProductBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    sizes: List[ProductSizeResponse] = []

    model_config = ConfigDict(from_attributes=True)


# --- Component Schemas ---
class ComponentBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    default_unit: str = Field(default="PCS", max_length=20)
    is_active: bool = True


class ComponentCreate(ComponentBase):
    pass


class ComponentUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    default_unit: Optional[str] = None
    is_active: Optional[bool] = None


class ComponentResponse(ComponentBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- Worker Schemas ---
class WorkerBase(BaseModel):
    worker_code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    phone: Optional[str] = None
    status: WorkerStatus = WorkerStatus.ACTIVE
    joining_date: Optional[date] = None
    notes: Optional[str] = None


class WorkerCreate(WorkerBase):
    pass


class WorkerUpdate(BaseModel):
    worker_code: Optional[str] = None
    name: Optional[str] = None
    phone: Optional[str] = None
    status: Optional[WorkerStatus] = None
    joining_date: Optional[date] = None
    notes: Optional[str] = None


class WorkerResponse(WorkerBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- Work Type Schemas ---
class WorkTypeBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    is_active: bool = True


class WorkTypeCreate(WorkTypeBase):
    pass


class WorkTypeUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class WorkTypeResponse(WorkTypeBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
