from collections import defaultdict
from datetime import date
from typing import List
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.daily_work import DailyWorkEntry
from app.models.inventory import MaterialIssue, MaterialIssueItem, MaterialReturn, MaterialReturnItem
from app.models.master_data import Component, Product, ProductSize, Worker, WorkType
from app.schemas.daily_report import MaterialLine, MovedLine, WorkerReport, WorkLine
from app.services.reports_service import ReportsService


class DailyReportService:
    def __init__(self, db: Session):
        self.db = db

    def workers(self, start: date, end: date, with_amounts: bool) -> List[WorkerReport]:
        """Everyone who was given material, gave some back or worked, from start to end."""
        given, moved, work = self._given(start, end), self._moved(start, end), self._work(start, end, with_amounts)
        active = given.keys() | moved.keys() | work.keys()
        if not active:
            return []
        held = defaultdict(list)
        for item in ReportsService(self.db).get_worker_held_stock():
            held[item.worker_id].append(
                MaterialLine(
                    product_name=item.product_name,
                    size_name=item.size_name,
                    component_name=item.component_name,
                    quantity=item.outstanding_quantity,
                    unit=item.unit,
                )
            )
        people = self.db.execute(
            select(Worker.id, Worker.worker_code, Worker.name)
            .where(Worker.id.in_(active))
            .order_by(Worker.name, Worker.worker_code)
        )
        return [
            WorkerReport(
                worker_id=p.id,
                worker_code=p.worker_code,
                worker_name=p.name,
                given=given[p.id],
                moved=moved[p.id],
                work=work[p.id],
                held_now=held[p.id],
                work_amount=sum(line.amount for line in work[p.id]) if with_amounts else None,
            )
            for p in people
        ]

    def _by_worker(self, stmt, line) -> defaultdict:
        found = defaultdict(list)
        for row in self.db.execute(stmt):
            values = dict(row._mapping)
            found[values.pop("worker_id")].append(line(**values))
        return found

    def _given(self, start: date, end: date) -> defaultdict:
        shown = (
            MaterialIssue.worker_id,
            Product.name.label("product_name"),
            ProductSize.size_name,
            Component.name.label("component_name"),
            MaterialIssueItem.unit,
        )
        return self._by_worker(
            select(*shown, func.sum(MaterialIssueItem.quantity_issued).label("quantity"))
            .join(MaterialIssueItem, MaterialIssueItem.material_issue_id == MaterialIssue.id)
            .join(Product, MaterialIssue.product_id == Product.id)
            .join(ProductSize, MaterialIssue.product_size_id == ProductSize.id)
            .join(Component, MaterialIssueItem.component_id == Component.id)
            .where(MaterialIssue.issue_date.between(start, end))
            .group_by(*shown)
            .order_by(Product.name, ProductSize.size_name, Component.name),
            MaterialLine,
        )

    def _moved(self, start: date, end: date) -> defaultdict:
        shown = (
            MaterialIssue.worker_id,
            Product.name.label("product_name"),
            ProductSize.size_name,
            Component.name.label("component_name"),
            MaterialReturnItem.movement_type,
            MaterialReturnItem.unit,
        )
        return self._by_worker(
            select(*shown, func.sum(MaterialReturnItem.quantity).label("quantity"))
            .join(MaterialReturn, MaterialReturn.material_issue_id == MaterialIssue.id)
            .join(MaterialReturnItem, MaterialReturnItem.material_return_id == MaterialReturn.id)
            .join(MaterialIssueItem, MaterialReturnItem.material_issue_item_id == MaterialIssueItem.id)
            .join(Product, MaterialIssue.product_id == Product.id)
            .join(ProductSize, MaterialIssue.product_size_id == ProductSize.id)
            .join(Component, MaterialIssueItem.component_id == Component.id)
            .where(MaterialReturn.return_date.between(start, end))
            .group_by(*shown)
            .order_by(Product.name, ProductSize.size_name, Component.name, MaterialReturnItem.movement_type),
            MovedLine,
        )

    def _work(self, start: date, end: date, with_amounts: bool) -> defaultdict:
        shown = (
            DailyWorkEntry.worker_id,
            Product.name.label("product_name"),
            ProductSize.size_name,
            WorkType.name.label("work_type_name"),
            DailyWorkEntry.unit,
        )
        found = self._by_worker(
            select(
                *shown,
                func.sum(DailyWorkEntry.quantity).label("quantity"),
                func.sum(DailyWorkEntry.amount).label("amount"),
            )
            .join(Product, DailyWorkEntry.product_id == Product.id)
            .join(ProductSize, DailyWorkEntry.product_size_id == ProductSize.id)
            .join(WorkType, DailyWorkEntry.work_type_id == WorkType.id)
            .where(DailyWorkEntry.work_date.between(start, end))
            .group_by(*shown)
            .order_by(Product.name, ProductSize.size_name, WorkType.name),
            WorkLine,
        )
        if not with_amounts:
            for line in (line for lines in found.values() for line in lines):
                line.amount = None
        return found
