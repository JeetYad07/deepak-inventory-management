import uuid
from typing import Annotated
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.inventory import WorkerMaterialBalanceResponse
from app.services.inventory_service import InventoryService

router = APIRouter()


@router.get("/{id}/material-balance", response_model=WorkerMaterialBalanceResponse, summary="Get material balance held by a worker")
def get_worker_material_balance(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> WorkerMaterialBalanceResponse:
    service = InventoryService(db)
    return service.get_worker_material_balance(id)
