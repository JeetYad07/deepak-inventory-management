import uuid
from typing import Annotated, List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_supervisor_or_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.inventory import (
    ProcessingBatchCreate,
    ProcessingBatchResponse,
    ProcessingOutputCreate,
)
from app.services.inventory_service import InventoryService

router = APIRouter()


@router.post("", response_model=ProcessingBatchResponse, status_code=status.HTTP_201_CREATED, summary="Create a machine processing batch")
def create_processing_batch(
    data: ProcessingBatchCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> ProcessingBatchResponse:
    service = InventoryService(db)
    return service.create_processing_batch(data, current_user.id)


@router.get("", response_model=List[ProcessingBatchResponse], summary="List processing batches")
def list_processing_batches(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> List[ProcessingBatchResponse]:
    service = InventoryService(db)
    return service.list_processing_batches(skip=skip, limit=limit)


@router.get("/{id}", response_model=ProcessingBatchResponse, summary="Get processing batch by ID")
def get_processing_batch(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> ProcessingBatchResponse:
    service = InventoryService(db)
    return service.get_processing_batch(id)


@router.post("/{id}/outputs", response_model=ProcessingBatchResponse, summary="Add component outputs to a processing batch")
def add_processing_outputs(
    id: uuid.UUID,
    outputs: List[ProcessingOutputCreate],
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> ProcessingBatchResponse:
    service = InventoryService(db)
    return service.add_processing_outputs(id, outputs)
