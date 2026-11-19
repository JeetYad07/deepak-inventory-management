import uuid
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_current_active_user,
    require_owner,
    require_supervisor_or_owner,
)
from app.db.session import get_db
from app.models.inventory import AdjustmentStatus
from app.models.user import User
from app.schemas.inventory import (
    StockAdjustmentAction,
    StockAdjustmentCreate,
    StockAdjustmentResponse,
)
from app.services.inventory_service import InventoryService

router = APIRouter()


@router.post("", response_model=StockAdjustmentResponse, status_code=status.HTTP_201_CREATED, summary="Request a stock adjustment (Supervisor or Owner)")
def request_stock_adjustment(
    data: StockAdjustmentCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> StockAdjustmentResponse:
    service = InventoryService(db)
    return service.request_stock_adjustment(data, current_user.id)


@router.get("", response_model=List[StockAdjustmentResponse], summary="List stock adjustment requests")
def list_stock_adjustments(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    status: Optional[AdjustmentStatus] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> List[StockAdjustmentResponse]:
    service = InventoryService(db)
    return service.list_adjustments(status=status, skip=skip, limit=limit)


@router.post("/{id}/approve", response_model=StockAdjustmentResponse, summary="Approve a stock adjustment (Owner only)")
def approve_stock_adjustment(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> StockAdjustmentResponse:
    service = InventoryService(db)
    return service.approve_stock_adjustment(id, current_user)


@router.post("/{id}/reject", response_model=StockAdjustmentResponse, summary="Reject a stock adjustment (Owner only)")
def reject_stock_adjustment(
    id: uuid.UUID,
    action: StockAdjustmentAction,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> StockAdjustmentResponse:
    service = InventoryService(db)
    return service.reject_stock_adjustment(id, current_user, rejection_reason=action.remarks)
