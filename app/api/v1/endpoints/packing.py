import uuid
from datetime import date
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_supervisor_or_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.production import (
    PackingRecordCreate,
    PackingRecordResponse,
)
from app.services.production_service import ProductionService

router = APIRouter()


@router.post("", response_model=PackingRecordResponse, status_code=status.HTTP_201_CREATED, summary="Create a packing record")
def create_packing_record(
    data: PackingRecordCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> PackingRecordResponse:
    service = ProductionService(db)
    return service.create_packing_record(data, current_user.id)


@router.get("", response_model=List[PackingRecordResponse], summary="List packing records")
def list_packing_records(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    product_id: Optional[uuid.UUID] = Query(None),
    product_size_id: Optional[uuid.UUID] = Query(None),
    production_batch_id: Optional[uuid.UUID] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> List[PackingRecordResponse]:
    service = ProductionService(db)
    return service.list_packing_records(
        product_id=product_id,
        product_size_id=product_size_id,
        production_batch_id=production_batch_id,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=limit,
    )
