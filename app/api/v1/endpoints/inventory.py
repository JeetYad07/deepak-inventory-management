import uuid
from decimal import Decimal
from typing import Annotated, Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.inventory import ComponentStock, StockTransaction, StockTransactionType
from app.models.master_data import Component, Product, ProductSize
from app.models.user import User
from app.schemas.inventory import (
    ComponentStockResponse,
    StockTransactionResponse,
)

router = APIRouter()


@router.get("/components", response_model=List[ComponentStockResponse], summary="Get warehouse component stock")
def get_component_stocks(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    product_id: Optional[uuid.UUID] = Query(None),
    product_size_id: Optional[uuid.UUID] = Query(None),
    component_id: Optional[uuid.UUID] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> List[ComponentStockResponse]:
    stmt = (
        select(
            ComponentStock.id,
            ComponentStock.product_id,
            ComponentStock.product_size_id,
            ComponentStock.component_id,
            ComponentStock.quantity,
            ComponentStock.unit,
            Product.name.label("product_name"),
            ProductSize.size_name.label("size_name"),
            Component.name.label("component_name"),
        )
        .join(Product, ComponentStock.product_id == Product.id)
        .join(ProductSize, ComponentStock.product_size_id == ProductSize.id)
        .join(Component, ComponentStock.component_id == Component.id)
    )
    if product_id:
        stmt = stmt.where(ComponentStock.product_id == product_id)
    if product_size_id:
        stmt = stmt.where(ComponentStock.product_size_id == product_size_id)
    if component_id:
        stmt = stmt.where(ComponentStock.component_id == component_id)

    stmt = stmt.order_by(Product.name, ProductSize.size_name, Component.name, ComponentStock.id)
    stmt = stmt.offset(skip).limit(limit)
    rows = db.execute(stmt).all()

    return [
        ComponentStockResponse(
            id=r.id,
            product_id=r.product_id,
            product_size_id=r.product_size_id,
            component_id=r.component_id,
            quantity=r.quantity,
            unit=r.unit,
            product_name=r.product_name,
            size_name=r.size_name,
            component_name=r.component_name,
        )
        for r in rows
    ]


@router.get("/components/{component_id}", response_model=List[ComponentStockResponse], summary="Get stock for a specific component across all products and sizes")
def get_stock_by_component(
    component_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> List[ComponentStockResponse]:
    return get_component_stocks(
        db=db,
        current_user=current_user,
        component_id=component_id,
        skip=skip,
        limit=limit,
    )


@router.get("/summary", summary="Get inventory summary by component")
def get_inventory_summary(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> List[Dict[str, Any]]:
    stmt = (
        select(
            Component.id.label("component_id"),
            Component.code.label("component_code"),
            Component.name.label("component_name"),
            Component.default_unit.label("unit"),
            func.coalesce(func.sum(ComponentStock.quantity), Decimal("0.000")).label("total_quantity"),
        )
        .outerjoin(ComponentStock, Component.id == ComponentStock.component_id)
        .group_by(Component.id, Component.code, Component.name, Component.default_unit)
        .order_by(Component.name)
    )
    rows = db.execute(stmt).all()
    return [
        {
            "component_id": str(r.component_id),
            "component_code": r.component_code,
            "component_name": r.component_name,
            "unit": r.unit,
            "total_quantity": r.total_quantity,
        }
        for r in rows
    ]


@router.get("/transactions", response_model=List[StockTransactionResponse], summary="Get stock transactions ledger")
def get_stock_transactions(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    product_id: Optional[uuid.UUID] = Query(None),
    product_size_id: Optional[uuid.UUID] = Query(None),
    component_id: Optional[uuid.UUID] = Query(None),
    transaction_type: Optional[StockTransactionType] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> List[StockTransactionResponse]:
    stmt = select(StockTransaction).order_by(StockTransaction.transaction_date.desc(), StockTransaction.id)
    if product_id:
        stmt = stmt.where(StockTransaction.product_id == product_id)
    if product_size_id:
        stmt = stmt.where(StockTransaction.product_size_id == product_size_id)
    if component_id:
        stmt = stmt.where(StockTransaction.component_id == component_id)
    if transaction_type:
        stmt = stmt.where(StockTransaction.transaction_type == transaction_type)

    stmt = stmt.offset(skip).limit(limit)
    txs = db.scalars(stmt).all()
    return [StockTransactionResponse.model_validate(tx) for tx in txs]
