from datetime import date, timedelta
from decimal import ROUND_FLOOR, Decimal
from typing import List
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.daily_work import DailyWorkEntry, WorkerPayment
from app.models.inventory import AdjustmentStatus, StockAdjustment
from app.models.master_data import Component, Product, ProductSize, Worker
from app.models.production import ProductionBatch, QualityRecord
from app.models.recipe import RecipeItem
from app.schemas.dashboard import Dashboard, DayMade, ProductMade, SizeMaterial, WorkerOfTheDay
from app.services.recipe_service import RecipeService
from app.services.setup_service import SetupService

LOW_BELOW_DAYS = 3
PACE_DAYS = 30
WEEK_DAYS = 7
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
        materials = self._materials(today)
        low = [m for m in materials if m.low]
        # Fixed blocks of 7 days, so the charts stay put while the owner steps through the days they show
        last = today - timedelta(days=(today - day).days // WEEK_DAYS * WEEK_DAYS)
        products = self._products(last)
        return Dashboard(
            day=day,
            made=made,
            accepted=accepted,
            rejected=rejected,
            to_check=made - accepted - rejected,
            made_day_before=self._made(day - timedelta(days=1)),
            work_amount=work_amount,
            workers_worked=workers_worked,
            workers=self._workers(day),
            week=self._week(last),
            products=products[:MOST_LISTED],
            other_products_made=sum((p.made for p in products[MOST_LISTED:]), NONE),
            owed=self._owed(),
            corrections_waiting=self.db.scalar(
                select(func.count(StockAdjustment.id)).where(StockAdjustment.status == AdjustmentStatus.PENDING)
            ),
            setup_unfinished=not all((setup.workers, setup.materials, setup.products, setup.work_types)),
            sizes_without_materials=len(setup.sizes_without_materials),
            work_types_without_rate=len(setup.work_types_without_rate),
            materials=materials[:max(len(low), MOST_LISTED)],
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

    def _week(self, last: date) -> List[DayMade]:
        first = last - timedelta(days=WEEK_DAYS - 1)
        in_week = ProductionBatch.production_date.between(first, last)
        made = dict(
            self.db.execute(
                select(ProductionBatch.production_date, func.sum(ProductionBatch.total_produced_quantity))
                .where(in_week)
                .group_by(ProductionBatch.production_date)
            ).all()
        )
        rejected = dict(
            self.db.execute(
                select(ProductionBatch.production_date, func.sum(QualityRecord.rejected_quantity))
                .join(QualityRecord, QualityRecord.production_batch_id == ProductionBatch.id)
                .where(in_week)
                .group_by(ProductionBatch.production_date)
            ).all()
        )
        days = [first + timedelta(days=n) for n in range(WEEK_DAYS)]
        return [DayMade(day=d, made=made.get(d, NONE), rejected=rejected.get(d, NONE)) for d in days]

    def _products(self, last: date) -> List[ProductMade]:
        made = func.sum(ProductionBatch.total_produced_quantity).label("made")
        rows = self.db.execute(
            select(Product.id, Product.name, made)
            .join(ProductionBatch, ProductionBatch.product_id == Product.id)
            .where(ProductionBatch.production_date.between(last - timedelta(days=WEEK_DAYS - 1), last))
            .group_by(Product.id, Product.name)
            .order_by(made.desc(), Product.name)
        )
        return [ProductMade(product_id=r.id, product_name=r.name, made=r.made) for r in rows]

    def _balances(self, worker_ids=None):
        """What every worker who has worked is owed. Below zero for an advance."""
        earned = (
            select(DailyWorkEntry.worker_id, func.sum(DailyWorkEntry.amount).label("total"))
            .group_by(DailyWorkEntry.worker_id)
        )
        paid = (
            select(WorkerPayment.worker_id, func.sum(WorkerPayment.amount).label("total"))
            .where(WorkerPayment.cancelled_at.is_(None))
            .group_by(WorkerPayment.worker_id)
        )
        if worker_ids is not None:
            earned = earned.where(DailyWorkEntry.worker_id.in_(worker_ids))
            paid = paid.where(WorkerPayment.worker_id.in_(worker_ids))
        earned, paid = earned.subquery(), paid.subquery()
        return (
            select(earned.c.worker_id, (earned.c.total - func.coalesce(paid.c.total, NONE)).label("balance"))
            .outerjoin(paid, paid.c.worker_id == earned.c.worker_id)
            .subquery()
        )

    def _owed(self) -> Decimal:
        """Only what is owed. One worker's advance does not pay another."""
        balance = self._balances().c.balance
        return self.db.scalar(select(func.coalesce(func.sum(balance), NONE)).where(balance > 0))

    def _workers(self, day: date) -> List[WorkerOfTheDay]:
        balances = self._balances(select(DailyWorkEntry.worker_id).where(DailyWorkEntry.work_date == day))
        plain_name = func.lower(func.trim(Worker.name))
        shared = set(self.db.scalars(select(plain_name).group_by(plain_name).having(func.count() > 1)))
        amount = func.sum(DailyWorkEntry.amount).label("amount")
        rows = self.db.execute(
            select(Worker.id, Worker.worker_code, Worker.name, plain_name.label("plain_name"), amount, balances.c.balance)
            .join(DailyWorkEntry, DailyWorkEntry.worker_id == Worker.id)
            .join(balances, balances.c.worker_id == Worker.id)
            .where(DailyWorkEntry.work_date == day)
            .group_by(Worker.id, Worker.worker_code, Worker.name, balances.c.balance)
            .order_by(amount.desc(), Worker.name)
            .limit(MOST_LISTED)
        )
        return [
            WorkerOfTheDay(
                worker_id=r.id,
                worker_code=r.worker_code,
                name=r.name,
                name_is_shared=r.plain_name in shared,
                amount=r.amount,
                balance=r.balance,
            )
            for r in rows
        ]

    def _materials(self, today: date) -> List[SizeMaterial]:
        """How long the material lasts for every size in recent use, scarcest first.

        Low sizes not made in the last week come after the other low ones, so finished
        runs do not hide what is running out now.
        """
        sizes = {
            row.id: row
            for row in self.db.execute(
                select(
                    ProductSize.id,
                    ProductSize.size_name,
                    Product.name.label("product_name"),
                    func.sum(ProductionBatch.total_produced_quantity).label("made"),
                    func.count(ProductionBatch.production_date.distinct()).label("days"),
                    func.max(ProductionBatch.production_date).label("last_made"),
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

        found = []
        for size_id, (pieces, name) in scarcest.items():
            size = sizes[size_id]
            days_left = pieces * size.days / size.made
            row = SizeMaterial(
                product_size_id=size_id,
                product_name=size.product_name,
                size_name=size.size_name,
                component_name=name,
                pieces_left=pieces,
                days_left=days_left.quantize(Decimal("0.1"), ROUND_FLOOR),
                low=days_left < LOW_BELOW_DAYS,
            )
            idle = size.last_made < today - timedelta(days=WEEK_DAYS)
            found.append((not row.low, row.low and idle, days_left, size.product_name, size.size_name, row))
        return [row for *_, row in sorted(found, key=lambda f: f[:-1])]
