import uuid
from datetime import date
from decimal import Decimal
from typing import List
from pydantic import BaseModel


class LowMaterial(BaseModel):
    product_size_id: uuid.UUID
    product_name: str
    size_name: str
    component_name: str  # the scarcest material, which decides how many pieces can be made
    pieces_left: int
    days_left: Decimal


class Dashboard(BaseModel):
    # Figures of the chosen day
    day: date
    made: Decimal
    accepted: Decimal
    rejected: Decimal
    to_check: Decimal
    made_day_before: Decimal
    work_amount: Decimal
    workers_worked: int
    # As of now, whichever day is chosen
    owed: Decimal
    corrections_waiting: int
    setup_unfinished: bool  # no workers, materials, products or types of work yet
    sizes_without_materials: int
    work_types_without_rate: int
    low_materials: List[LowMaterial]
    more_low: int
