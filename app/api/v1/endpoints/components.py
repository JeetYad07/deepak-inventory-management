import uuid
from typing import Annotated, List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.master_data import (
    ComponentCreate,
    ComponentResponse,
    ComponentUpdate,
)
from app.services.master_data_service import ComponentService

router = APIRouter()


@router.get("", response_model=List[ComponentResponse], summary="List all components")
def list_components(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    active_only: bool = Query(False),
) -> List[ComponentResponse]:
    service = ComponentService(db)
    return service.list_components(skip=skip, limit=limit, active_only=active_only)


@router.post("", response_model=ComponentResponse, status_code=status.HTTP_201_CREATED, summary="Create a new component (Owner only)")
def create_component(
    data: ComponentCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> ComponentResponse:
    service = ComponentService(db)
    return service.create_component(data)


@router.put("/{id}", response_model=ComponentResponse, summary="Update a component (Owner only)")
def update_component(
    id: uuid.UUID,
    data: ComponentUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> ComponentResponse:
    service = ComponentService(db)
    return service.update_component(id, data)
