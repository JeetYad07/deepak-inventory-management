import uuid
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_supervisor_or_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.inventory import (
    MaterialIssueCreate,
    MaterialIssueResponse,
    MaterialReturnCreate,
    MaterialReturnResponse,
)
from app.services.inventory_service import InventoryService

router = APIRouter()


@router.post("", response_model=MaterialIssueResponse, status_code=status.HTTP_201_CREATED, summary="Issue components to worker")
def create_material_issue(
    data: MaterialIssueCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> MaterialIssueResponse:
    service = InventoryService(db)
    return service.create_material_issue(data, current_user.id)


@router.get("", response_model=List[MaterialIssueResponse], summary="List material issues")
def list_material_issues(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    worker_id: Optional[uuid.UUID] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> List[MaterialIssueResponse]:
    service = InventoryService(db)
    return service.list_material_issues(skip=skip, limit=limit, worker_id=worker_id)


@router.get("/{id}", response_model=MaterialIssueResponse, summary="Get material issue by ID")
def get_material_issue(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> MaterialIssueResponse:
    service = InventoryService(db)
    return service.get_material_issue(id)


@router.post("/{id}/returns", response_model=MaterialReturnResponse, status_code=status.HTTP_201_CREATED, summary="Record returns, consumption, or scrap from worker issue")
def record_material_return(
    id: uuid.UUID,
    data: MaterialReturnCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_supervisor_or_owner)],
) -> MaterialReturnResponse:
    service = InventoryService(db)
    return service.record_material_returns(id, data, current_user.id)
