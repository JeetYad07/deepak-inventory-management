from datetime import date
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.models.numbering import NumberSequence


def assign_number(
    db: Session,
    column: InstrumentedAttribute,
    prefix: str,
    on_date: date,
    requested: Optional[str],
    label: str,
) -> str:
    """Return the requested number if it is free, else the next one, such as ISS-2026-0001.

    The counter belongs to the caller's transaction: a refused document uses up no number,
    and a simultaneous request waits for this one to finish.
    """

    def is_taken(number: str) -> bool:
        return db.scalar(select(column).where(column == number)) is not None

    if requested:
        if is_taken(requested):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{label} '{requested}' already exists."
            )
        return requested

    while True:
        number = f"{prefix}-{on_date.year}-{_next_value(db, prefix, on_date.year):04d}"
        if not is_taken(number):  # someone may have typed this number by hand
            return number


def _next_value(db: Session, prefix: str, year: int) -> int:
    dialect = postgresql if db.get_bind().dialect.name == "postgresql" else sqlite
    stmt = (
        dialect.insert(NumberSequence)
        .values(prefix=prefix, year=year, last_value=1)
        .on_conflict_do_update(
            index_elements=[NumberSequence.prefix, NumberSequence.year],
            set_={"last_value": NumberSequence.last_value + 1},
        )
        .returning(NumberSequence.last_value)
    )
    return db.execute(stmt).scalar_one()
