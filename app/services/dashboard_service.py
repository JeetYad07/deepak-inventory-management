from datetime import date, timedelta
from decimal import Decimal
from typing import List
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.daily_work import DailyWorkEntry, WorkerPayment
from app.models.inventory import AdjustmentStatus, StockAdjustment
from app.models.master_data import Component, Product, ProductSize
from app.models.production import ProductionBatch, QualityRecord
from app.models.recipe import RecipeItem
from app.schemas.dashboard import Dashboard, LowMaterial
from app.services.recipe_service import RecipeService
from app.services.setup_service import SetupService

LOW_BELOW_DAYS = 3
PACE_DAYS = 7
MOST_LISTED = 5
NONE = Decimal("0")


class DashboardService:
    def __init__(self, db: Session):
        self.db = db

    def summary(self, day: date, today: date) -> Dashboard:
        made = self._made(day)
        accepted, rejected = self._checked(day)
        work_amount, workers_worked = self.db.execute(
            select(
                func.coalesce(func.sum(DailyWorkEntry.amount), NONE),
                func.count(DailyWorkEntry.worker_id.distinct()),
            ).where(DailyWorkEntry.work_date == day)
        ).one()
        setup = SetupService(self.db).summary(today)
        low = self._low_materials(today)
        return Dashboard(
            day=day,
            made=made,
            accepted=accepted,
            rejected=rejected,
            to_check=made - accepted - rejected,
            made_day_before=self._made(day - timedelta(days=1)),
            work_amount=work_amount,
            workers_worked=workers_worked,
            owed=self._owed(),
            corrections_waiting=self.db.scalar(
                select(func.count(StockAdjustment.id)).where(StockAdjustment.status == AdjustmentStatus.PENDING)
            ),
            setup_unfinished=not all((setup.workers, setup.materials, setup.products, setup.work_types)),
            sizes_without_materials=len(setup.sizes_without_materials),
            work_types_without_rate=len(setup.work_types_without_rate),
            low_materials=low[:MOST_LISTED],
            more_low=max(0, len(low) - MOST_LISTED),
        )

    def _made(self, day: date) -> Decimal:
        made = func.coalesce(func.sum(ProductionBatch.total_produced_quantity), NONE)
        return self.db.scalar(select(made).where(ProductionBatch.production_date == day))

    def _checked(self, day: date):
        """Pieces made that day that have passed and failed, whenever they were checked."""
        return self.db.execute(
            select(
                func.coalesce(func.sum(QualityRecord.accepted_quantity), NONE),
                func.coalesce(func.sum(QualityRecord.rejected_quantity), NONE),
            )
            .join(ProductionBatch, QualityRecord.production_batch_id == ProductionBatch.id)
            .where(ProductionBatch.production_date == day)
        ).one()

    def _owed(self) -> Decimal:
        """Only what is owed. One worker's advance does not pay another."""
        earned = (
            select(DailyWorkEntry.worker_id, func.sum(DailyWorkEntry.amount).label("total"))
            .group_by(DailyWorkEntry.worker_id)
            .subquery()
        )
        paid = (
            select(WorkerPayment.worker_id, func.sum(WorkerPayment.amount).label("total"))
            .group_by(WorkerPayment.worker_id)
            .subquery()
        )
        balance = earned.c.total - func.coalesce(paid.c.total, NONE)
        return self.db.scalar(
            select(func.coalesce(func.sum(balance), NONE))
            .select_from(earned)
            .outerjoin(paid, paid.c.worker_id == earned.c.worker_id)
            .where(balance > 0)
        )

    def _low_materials(self, today: date) -> List[LowMaterial]:
        """Sizes in recent use whose material covers less than three days, scarcest first."""
        sizes = {
            row.id: row
            for row in self.db.execute(
                select(
                    ProductSize.id,
                    ProductSize.size_name,
                    Product.name.label("product_name"),
                    func.sum(ProductionBatch.total_produced_quantity).label("made"),
                    func.count(ProductionBatch.production_date.distinct()).label("days"),
                )
                .join(Product, ProductSize.product_id == Product.id)
                .join(ProductionBatch, ProductionBatch.product_size_id == ProductSize.id)
                .where(
                    Product.is_active,
                    ProductSize.is_active,
                    ProductionBatch.production_date >= today - timedelta(days=PACE_DAYS),
                    ProductionBatch.production_date < today,
                )
                .group_by(ProductSize.id, ProductSize.size_name, Product.name)
            )
        }
        on_hand = RecipeService(self.db).on_hand(sizes)
        scarcest = {}
        for size_id, component_id, needed, name in self.db.execute(
            select(RecipeItem.product_size_id, RecipeItem.component_id, RecipeItem.quantity_per_piece, Component.name)
            .join(Component, RecipeItem.component_id == Component.id)
            .where(RecipeItem.product_size_id.in_(sizes))
            .order_by(Component.name)
        ):
            in_warehouse, with_workers = on_hand.get((size_id, component_id), (NONE, NONE))
            pieces = max(0, int((in_warehouse + with_workers) / needed))
            if size_id not in scarcest or pieces < scarcest[size_id][0]:
                scarcest[size_id] = (pieces, name)

        low = []
        for size_id, (pieces, name) in scarcest.items():
            size = sizes[size_id]
            days_left = pieces * size.days / size.made
            if days_left < LOW_BELOW_DAYS:
                low.append(
                    LowMaterial(
                        product_size_id=size_id,
                        product_name=size.product_name,
                        size_name=size.size_name,
                        component_name=name,
                        pieces_left=pieces,
                        days_left=round(days_left, 1),
                    )
                )
        return sorted(low, key=lambda m: (m.days_left, m.product_name, m.size_name))
