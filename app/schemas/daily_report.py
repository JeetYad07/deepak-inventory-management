import uuid
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel

from app.models.inventory import MaterialMovementType


class MaterialLine(BaseModel):
    product_name: str
    size_name: str
    component_name: str
    quantity: Decimal
    unit: str


class MovedLine(MaterialLine):
    movement_type: MaterialMovementType


class WorkLine(BaseModel):
    product_name: str
    size_name: str
    work_type_name: str
    quantity: Decimal
    unit: str
    amount: Optional[Decimal]  # empty for someone who may not see wages


class WorkerReport(BaseModel):
    """Types of work are never added up: the same piece passes through several."""

    worker_id: uuid.UUID
    worker_code: str
    worker_name: str
    given: List[MaterialLine]
    moved: List[MovedLine]
    work: List[WorkLine]
    held_now: List[MaterialLine]  # as of now, whichever days are chosen
    work_amount: Optional[Decimal]
