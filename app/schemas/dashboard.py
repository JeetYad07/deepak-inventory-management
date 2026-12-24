import uuid
from datetime import date
from decimal import Decimal
from typing import List
from pydantic import BaseModel


class SizeMaterial(BaseModel):
    product_size_id: uuid.UUID
    product_name: str
    size_name: str
    component_name: str  # the scarcest material, which decides how many pieces can be made
    pieces_left: int
    days_left: Decimal  # rounded down
    low: bool


class DayMade(BaseModel):
    day: date
    made: Decimal
    rejected: Decimal


class ProductMade(BaseModel):
    product_id: uuid.UUID
    product_name: str
    made: Decimal


class WorkerOfTheDay(BaseModel):
    worker_id: uuid.UUID
    worker_code: str
    name: str
    name_is_shared: bool  # the code then tells them apart
    amount: Decimal  # earned that day
    balance: Decimal  # owed as of now, below zero for an advance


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
    workers: List[WorkerOfTheDay]  # those who earned most
    # The 7 days shown in the charts
    week: List[DayMade]
    products: List[ProductMade]  # most made first
    other_products_made: Decimal
    # As of now, whichever day is chosen
    owed: Decimal
    corrections_waiting: int
    setup_unfinished: bool  # no workers, materials, products or types of work yet
    sizes_without_materials: int
    work_types_without_rate: int
    materials: List[SizeMaterial]  # every low size, then others up to five in all
    # The first five low sizes and how many more. Phones still open on the older page list these.
    low_materials: List[SizeMaterial]
    more_low: int
