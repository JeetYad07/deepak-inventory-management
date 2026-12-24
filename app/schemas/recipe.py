import uuid
from decimal import Decimal
from typing import List
from pydantic import BaseModel, Field


class RecipeItemInput(BaseModel):
    component_id: uuid.UUID
    quantity_per_piece: Decimal = Field(..., gt=0, max_digits=12, decimal_places=3)


class RecipeUpdate(BaseModel):
    items: List[RecipeItemInput]


class RecipeItemResponse(BaseModel):
    component_id: uuid.UUID
    component_name: str
    quantity_per_piece: Decimal
    unit: str


class MaterialRequirementItem(BaseModel):
    component_id: uuid.UUID
    component_name: str
    unit: str
    required: Decimal
    in_warehouse: Decimal
    with_workers: Decimal
    shortage: Decimal


class MaterialRequirementResponse(BaseModel):
    quantity: Decimal
    can_produce: bool
    items: List[MaterialRequirementItem]
