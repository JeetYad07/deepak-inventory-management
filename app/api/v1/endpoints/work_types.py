import uuid
from typing import Annotated, List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.master_data import (
    WorkTypeCreate,
    WorkTypeResponse,
    WorkTypeUpdate,
)
from app.services.master_data_service import WorkTypeService

router = APIRouter()


@router.get("", response_model=List[WorkTypeResponse], summary="List all work types")
def list_work_types(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    active_only: bool = Query(False),
) -> List[WorkTypeResponse]:
    service = WorkTypeService(db)
    return service.list_work_types(skip=skip, limit=limit, active_only=active_only)


@router.post("", response_model=WorkTypeResponse, status_code=status.HTTP_201_CREATED, summary="Create a new work type (Owner only)")
def create_work_type(
    data: WorkTypeCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> WorkTypeResponse:
    service = WorkTypeService(db)
    return service.create_work_type(data)


@router.put("/{id}", response_model=WorkTypeResponse, summary="Update work type (Owner only)")
def update_work_type(
    id: uuid.UUID,
    data: WorkTypeUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> WorkTypeResponse:
    service = WorkTypeService(db)
    return service.update_work_type(id, data)
