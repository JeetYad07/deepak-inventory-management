import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, List, Optional
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints

from app.models.master_data import WorkerStatus


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
SizeName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


# --- Product Size Schemas ---
class ProductSizeBase(BaseModel):
    size_name: SizeName
    is_active: bool = True
    piece_weight_grams: Optional[Decimal] = Field(None, gt=0, max_digits=10, decimal_places=3)


class ProductSizeCreate(ProductSizeBase):
    pass


class ProductSizeUpdate(BaseModel):
    size_name: Optional[SizeName] = None
    is_active: Optional[bool] = None
    piece_weight_grams: Optional[Decimal] = Field(None, gt=0, max_digits=10, decimal_places=3)


# Saved rows are always shown, even if they break a rule made later
class ProductSizeResponse(ProductSizeBase):
    size_name: str
    id: uuid.UUID
    product_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- Product Schemas ---
class ProductBase(BaseModel):
    code: Optional[Code] = None  # made by the server when left out
    name: Name
    description: Optional[str] = None
    is_active: bool = True


class ProductCreate(ProductBase):
    initial_sizes: Annotated[
        Optional[List[SizeName]],
        BeforeValidator(lambda sizes: [s for s in sizes if str(s).strip()] if isinstance(sizes, list) else sizes),
    ] = None


class ProductUpdate(BaseModel):
    code: Optional[Code] = None
    name: Optional[Name] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class ProductResponse(ProductBase):
    code: str
    name: str
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    sizes: List[ProductSizeResponse] = []

    model_config = ConfigDict(from_attributes=True)


# --- Component Schemas ---
class ComponentBase(BaseModel):
    code: Optional[Code] = None  # made by the server when left out
    name: Name
    description: Optional[str] = None
    default_unit: str = Field(default="PCS", max_length=20)
    is_active: bool = True


class ComponentCreate(ComponentBase):
    pass


class ComponentUpdate(BaseModel):
    code: Optional[Code] = None
    name: Optional[Name] = None
    description: Optional[str] = None
    default_unit: Optional[str] = None
    is_active: Optional[bool] = None


class ComponentResponse(ComponentBase):
    code: str
    name: str
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- Worker Schemas ---
class WorkerBase(BaseModel):
    worker_code: Optional[Code] = None  # made by the server when left out
    name: Name
    phone: Optional[str] = None
    status: WorkerStatus = WorkerStatus.ACTIVE
    joining_date: Optional[date] = None
    notes: Optional[str] = None


class WorkerCreate(WorkerBase):
    pass


class WorkerUpdate(BaseModel):
    worker_code: Optional[Code] = None
    name: Optional[Name] = None
    phone: Optional[str] = None
    status: Optional[WorkerStatus] = None
    joining_date: Optional[date] = None
    notes: Optional[str] = None


class WorkerResponse(WorkerBase):
    worker_code: str
    name: str
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- Work Type Schemas ---
class WorkTypeBase(BaseModel):
    code: Optional[Code] = None  # made by the server when left out
    name: Name
    description: Optional[str] = None
    is_active: bool = True


class WorkTypeCreate(WorkTypeBase):
    pass


class WorkTypeUpdate(BaseModel):
    code: Optional[Code] = None
    name: Optional[Name] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class WorkTypeResponse(WorkTypeBase):
    code: str
    name: str
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
