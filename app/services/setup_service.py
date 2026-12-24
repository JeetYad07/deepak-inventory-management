from datetime import date
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.models.daily_work import WorkRate
from app.models.master_data import Component, Product, ProductSize, Worker, WorkerStatus, WorkType
from app.models.recipe import RecipeItem
from app.schemas.setup import SetupSummary


class SetupService:
    def __init__(self, db: Session):
        self.db = db

    def summary(self, today: date) -> SetupSummary:
        def count(model, in_use) -> int:
            return self.db.scalar(select(func.count()).select_from(model).where(in_use))

        sizes = (
            select(ProductSize.id)
            .join(ProductSize.product)
            .where(
                Product.is_active,
                ProductSize.is_active,
                ~exists().where(RecipeItem.product_size_id == ProductSize.id),
            )
        )
        has_normal_rate = exists().where(
            WorkRate.work_type_id == WorkType.id,
            WorkRate.product_id.is_(None),
            WorkRate.is_active,
            WorkRate.effective_from <= today,
        )
        return SetupSummary(
            workers=count(Worker, Worker.status == WorkerStatus.ACTIVE),
            materials=count(Component, Component.is_active),
            products=count(Product, Product.is_active),
            work_types=count(WorkType, WorkType.is_active),
            sizes_without_materials=list(self.db.scalars(sizes)),
            work_types_without_rate=list(self.db.scalars(select(WorkType.id).where(WorkType.is_active, ~has_normal_rate))),
        )
