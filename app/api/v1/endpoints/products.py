import uuid
from typing import Annotated, List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.master_data import (
    ProductCreate,
    ProductResponse,
    ProductSizeCreate,
    ProductSizeResponse,
    ProductUpdate,
)
from app.services.master_data_service import ProductService

router = APIRouter()


@router.get("", response_model=List[ProductResponse], summary="List all products")
def list_products(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    active_only: bool = Query(False),
) -> List[ProductResponse]:
    service = ProductService(db)
    return service.list_products(skip=skip, limit=limit, active_only=active_only)


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED, summary="Create a new product (Owner only)")
def create_product(
    data: ProductCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> ProductResponse:
    service = ProductService(db)
    return service.create_product(data)


@router.get("/{id}", response_model=ProductResponse, summary="Get product by ID")
def get_product(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> ProductResponse:
    service = ProductService(db)
    return service.get_product(id)


@router.put("/{id}", response_model=ProductResponse, summary="Update product (Owner only)")
def update_product(
    id: uuid.UUID,
    data: ProductUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> ProductResponse:
    service = ProductService(db)
    return service.update_product(id, data)


@router.get("/{id}/sizes", response_model=List[ProductSizeResponse], summary="Get sizes for a product")
def get_product_sizes(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> List[ProductSizeResponse]:
    service = ProductService(db)
    return service.get_sizes(id)


@router.post("/{id}/sizes", response_model=ProductSizeResponse, status_code=status.HTTP_201_CREATED, summary="Add a size to a product (Owner only)")
def add_product_size(
    id: uuid.UUID,
    data: ProductSizeCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> ProductSizeResponse:
    service = ProductService(db)
    return service.add_size(id, data)
