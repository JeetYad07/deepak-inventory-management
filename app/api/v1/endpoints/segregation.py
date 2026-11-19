import uuid
from typing import Annotated, List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_supervisor_or_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.inventory import (
    SegregationBatchCreate,
    SegregationBatchResponse,
)
from app.services.inventory_service import InventoryService

router = APIRouter()


@router.post("", response_model=SegregationBatchResponse, status_code=status.HTTP_201_CREATED, summary="Create a segregation batch (Draft)")
def create_segregation_batch(
    data: SegregationBatchCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> SegregationBatchResponse:
    service = InventoryService(db)
    return service.create_segregation_batch(data, current_user.id)


@router.get("", response_model=List[SegregationBatchResponse], summary="List segregation batches")
def list_segregation_batches(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> List[SegregationBatchResponse]:
    service = InventoryService(db)
    return service.list_segregation_batches(skip=skip, limit=limit)


@router.get("/{id}", response_model=SegregationBatchResponse, summary="Get segregation batch by ID")
def get_segregation_batch(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> SegregationBatchResponse:
    service = InventoryService(db)
    return service.get_segregation_batch(id)


@router.post("/{id}/confirm", response_model=SegregationBatchResponse, summary="Confirm segregation batch and post component stock")
def confirm_segregation_batch(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> SegregationBatchResponse:
    service = InventoryService(db)
    return service.confirm_segregation_batch(id, current_user.id)
