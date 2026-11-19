import uuid
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_owner
from app.db.session import get_db
from app.models.master_data import WorkerStatus
from app.models.user import User
from app.schemas.master_data import (
    WorkerCreate,
    WorkerResponse,
    WorkerUpdate,
)
from app.services.master_data_service import WorkerService

router = APIRouter()


@router.get("", response_model=List[WorkerResponse], summary="List all workers")
def list_workers(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[WorkerStatus] = Query(None),
) -> List[WorkerResponse]:
    service = WorkerService(db)
    return service.list_workers(skip=skip, limit=limit, status=status)


@router.post("", response_model=WorkerResponse, status_code=status.HTTP_201_CREATED, summary="Create a new worker (Owner only)")
def create_worker(
    data: WorkerCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> WorkerResponse:
    service = WorkerService(db)
    return service.create_worker(data)


@router.get("/{id}", response_model=WorkerResponse, summary="Get worker by ID")
def get_worker(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> WorkerResponse:
    service = WorkerService(db)
    return service.get_worker(id)


@router.put("/{id}", response_model=WorkerResponse, summary="Update worker (Owner only)")
def update_worker(
    id: uuid.UUID,
    data: WorkerUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> WorkerResponse:
    service = WorkerService(db)
    return service.update_worker(id, data)
