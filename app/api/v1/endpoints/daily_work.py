import uuid
from datetime import date
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_supervisor_or_owner
from app.db.session import get_db
from app.models.daily_work import EntryMethod
from app.models.user import User
from app.schemas.daily_work import (
    DailyWorkEntryResponse,
    DailyWorkEntryUpdate,
    OperationWiseRequest,
    WorkerWiseRequest,
)
from app.services.daily_work_service import DailyWorkService

router = APIRouter()


@router.post("/worker-wise", response_model=List[DailyWorkEntryResponse], status_code=status.HTTP_201_CREATED, summary="Record work using worker-wise entry method")
def record_worker_wise(
    data: WorkerWiseRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> List[DailyWorkEntryResponse]:
    service = DailyWorkService(db)
    return service.record_worker_wise(data, current_user.id)


@router.post("/operation-wise", response_model=List[DailyWorkEntryResponse], status_code=status.HTTP_201_CREATED, summary="Record work using operation-wise entry method")
def record_operation_wise(
    data: OperationWiseRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> List[DailyWorkEntryResponse]:
    service = DailyWorkService(db)
    return service.record_operation_wise(data, current_user.id)


@router.get("", response_model=List[DailyWorkEntryResponse], summary="List daily work entries with filters")
def list_daily_work_entries(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    worker_id: Optional[uuid.UUID] = Query(None),
    product_id: Optional[uuid.UUID] = Query(None),
    product_size_id: Optional[uuid.UUID] = Query(None),
    work_type_id: Optional[uuid.UUID] = Query(None),
    work_date: Optional[date] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    entry_method: Optional[EntryMethod] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> List[DailyWorkEntryResponse]:
    service = DailyWorkService(db)
    return service.list_entries(
        worker_id=worker_id,
        product_id=product_id,
        product_size_id=product_size_id,
        work_type_id=work_type_id,
        work_date=work_date,
        start_date=start_date,
        end_date=end_date,
        entry_method=entry_method,
        skip=skip,
        limit=limit,
    )


@router.get("/{id}", response_model=DailyWorkEntryResponse, summary="Get daily work entry by ID")
def get_daily_work_entry(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> DailyWorkEntryResponse:
    service = DailyWorkService(db)
    return service.get_entry(id)


@router.put("/{id}", response_model=DailyWorkEntryResponse, summary="Update daily work entry (Preserving historical rate)")
def update_daily_work_entry(
    id: uuid.UUID,
    data: DailyWorkEntryUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> DailyWorkEntryResponse:
    service = DailyWorkService(db)
    return service.update_entry(id, data)
