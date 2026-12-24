from datetime import date
from typing import Annotated
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.setup import SetupSummary
from app.services.setup_service import SetupService

router = APIRouter()


@router.get("/summary", response_model=SetupSummary, summary="What is set up and what is missing (Owner only)")
def get_setup_summary(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
    today: Annotated[date, Query(description="Today where the factory is, because the server's day may differ")],
) -> SetupSummary:
    return SetupService(db).summary(today)
