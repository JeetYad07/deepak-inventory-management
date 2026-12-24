import uuid
from decimal import Decimal
from typing import Collection, Dict, List, Tuple
from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.inventory import ComponentStock, MaterialIssue, MaterialIssueItem
from app.models.master_data import Component, ProductSize
from app.models.recipe import RecipeItem
from app.schemas.recipe import (
    MaterialRequirementItem,
    MaterialRequirementResponse,
    RecipeItemResponse,
    RecipeUpdate,
)


class RecipeService:
    def __init__(self, db: Session):
        self.db = db

    def _check_size(self, product_id: uuid.UUID, size_id: uuid.UUID, lock: bool = False) -> None:
        size = self.db.get(ProductSize, size_id, with_for_update=lock or None)
        if not size or size.product_id != product_id:
            raise HTTPException(status_code=404, detail="Product size not found.")

    def _items(self, size_id: uuid.UUID) -> List[RecipeItem]:
        stmt = (
            select(RecipeItem)
            .join(RecipeItem.component)
            .options(joinedload(RecipeItem.component))
            .where(RecipeItem.product_size_id == size_id)
            .order_by(Component.name, Component.id)
        )
        return list(self.db.scalars(stmt))

    def get_recipe(self, product_id: uuid.UUID, size_id: uuid.UUID) -> List[RecipeItemResponse]:
        self._check_size(product_id, size_id)
        return [
            RecipeItemResponse(
                component_id=item.component_id,
                component_name=item.component.name,
                quantity_per_piece=item.quantity_per_piece,
                unit=item.component.default_unit,
            )
            for item in self._items(size_id)
        ]

    def replace_recipe(self, product_id: uuid.UUID, size_id: uuid.UUID, data: RecipeUpdate) -> List[RecipeItemResponse]:
        self._check_size(product_id, size_id, lock=True)
        component_ids = {item.component_id for item in data.items}
        if len(component_ids) != len(data.items):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The same component appears more than once in this recipe."
            )
        found = set(self.db.scalars(select(Component.id).where(Component.id.in_(component_ids))))
        if found != component_ids:
            raise HTTPException(status_code=404, detail="Component not found.")

        self.db.execute(delete(RecipeItem).where(RecipeItem.product_size_id == size_id))
        self.db.add_all(RecipeItem(product_size_id=size_id, **item.model_dump()) for item in data.items)
        self.db.commit()
        return self.get_recipe(product_id, size_id)

    def on_hand(self, size_ids: Collection[uuid.UUID]) -> Dict[Tuple[uuid.UUID, uuid.UUID], Tuple[Decimal, Decimal]]:
        """What is in the warehouse and with workers, by product size and component."""
        outstanding = (
            MaterialIssueItem.quantity_issued
            - MaterialIssueItem.quantity_returned
            - MaterialIssueItem.quantity_consumed
            - MaterialIssueItem.quantity_scrapped
        )
        zero = Decimal("0.000")
        found = {
            (size_id, component_id): (quantity, zero)
            for size_id, component_id, quantity in self.db.execute(
                select(ComponentStock.product_size_id, ComponentStock.component_id, ComponentStock.quantity)
                .where(ComponentStock.product_size_id.in_(size_ids))
            )
        }
        for size_id, component_id, held in self.db.execute(
            select(MaterialIssue.product_size_id, MaterialIssueItem.component_id, func.sum(outstanding))
            .join(MaterialIssueItem.issue)
            .where(MaterialIssue.product_size_id.in_(size_ids))
            .group_by(MaterialIssue.product_size_id, MaterialIssueItem.component_id)
        ):
            found[size_id, component_id] = (found.get((size_id, component_id), (zero, zero))[0], held)
        return found

    def get_material_requirement(
        self, product_id: uuid.UUID, size_id: uuid.UUID, quantity: Decimal
    ) -> MaterialRequirementResponse:
        """Compare what a production run needs with what is on hand. Moves no stock."""
        self._check_size(product_id, size_id)
        recipe = self._items(size_id)
        if not recipe:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No recipe has been set for this product size."
            )

        on_hand = self.on_hand([size_id])
        zero = Decimal("0.000")
        items = []
        for item in recipe:
            required = item.quantity_per_piece * quantity
            in_warehouse, held = on_hand.get((size_id, item.component_id), (zero, zero))
            items.append(
                MaterialRequirementItem(
                    component_id=item.component_id,
                    component_name=item.component.name,
                    unit=item.component.default_unit,
                    required=required,
                    in_warehouse=in_warehouse,
                    with_workers=held,
                    shortage=max(zero, required - in_warehouse - held),
                )
            )
        return MaterialRequirementResponse(
            quantity=quantity,
            can_produce=all(i.shortage == 0 for i in items),
            items=items,
        )
