from typing import List
from pydantic import BaseModel


class ImportNote(BaseModel):
    sheet: str
    row: int  # as numbered in Excel
    message: str


class ImportResult(BaseModel):
    # New ones, found in a preview or added by a save
    workers: int
    materials: int
    products: int
    sizes: int
    skipped: List[ImportNote]
    mistakes: List[ImportNote]
    saved: bool
