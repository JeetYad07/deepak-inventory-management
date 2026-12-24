import uuid
from typing import List
from pydantic import BaseModel


class SetupSummary(BaseModel):
    """How many of each are in use, and what still has to be filled in."""
    workers: int
    materials: int
    products: int
    work_types: int
    sizes_without_materials: List[uuid.UUID]
    work_types_without_rate: List[uuid.UUID]
