from datetime import date
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.dashboard import Dashboard
from app.services.dashboard_service import DashboardService

router = APIRouter()


@router.get("", response_model=Dashboard, summary="The day's figures and what needs an answer (Owner only)")
def get_dashboard(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
    day: Annotated[date, Query(description="The day to show")],
    today: Annotated[date, Query(description="Today where the factory is, because the server's day may differ")],
) -> Dashboard:
    if day > today:
        raise HTTPException(status_code=422, detail="Choose today or an earlier day.")
    return DashboardService(db).summary(day, today)
