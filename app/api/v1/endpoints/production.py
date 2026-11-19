import uuid
from datetime import date
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_supervisor_or_owner
from app.db.session import get_db
from app.models.production import ProductionBatchStatus
from app.models.user import User
from app.schemas.production import (
    ProductionBatchCreate,
    ProductionBatchResponse,
    QualityCheckCreate,
)
from app.services.production_service import ProductionService

router = APIRouter()


@router.post("", response_model=ProductionBatchResponse, status_code=status.HTTP_201_CREATED, summary="Create a new production batch")
def create_production_batch(
    data: ProductionBatchCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> ProductionBatchResponse:
    service = ProductionService(db)
    return service.create_production_batch(data, current_user.id)


@router.get("", response_model=List[ProductionBatchResponse], summary="List production batches")
def list_production_batches(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    product_id: Optional[uuid.UUID] = Query(None),
    product_size_id: Optional[uuid.UUID] = Query(None),
    status: Optional[ProductionBatchStatus] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> List[ProductionBatchResponse]:
    service = ProductionService(db)
    return service.list_production_batches(
        product_id=product_id,
        product_size_id=product_size_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=limit,
    )


@router.get("/{id}", response_model=ProductionBatchResponse, summary="Get production batch by ID")
def get_production_batch(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> ProductionBatchResponse:
    service = ProductionService(db)
    return service.get_production_batch(id)


@router.post("/{id}/quality-check", response_model=ProductionBatchResponse, summary="Record quality check results for a production batch")
def record_quality_check(
    id: uuid.UUID,
    data: QualityCheckCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> ProductionBatchResponse:
    service = ProductionService(db)
    return service.record_quality_check(id, data, current_user.id)
