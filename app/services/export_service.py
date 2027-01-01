import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, Iterator, Tuple

from fastapi import HTTPException
from openpyxl import Workbook
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.daily_work import DailyWorkEntry, WorkerPayment
from app.models.inventory import MaterialIssue, MaterialIssueItem, MaterialMovementType
from app.models.master_data import Component, Product, ProductSize, Worker, WorkType
from app.services.daily_report_service import DailyReportService
from app.services.excel import add_sheet, to_bytes

MOVED = {
    MaterialMovementType.CONSUMPTION: "Used",
    MaterialMovementType.RETURN: "Returned",
    MaterialMovementType.SCRAP: "Scrap",
}


def _month(month: str) -> Tuple[date, date]:
    """The first day of a month such as 2026-12, and of the next one."""
    start = date.fromisoformat(f"{month}-01")
    return start, (start + timedelta(days=31)).replace(day=1)


class ExportService:
    def __init__(self, db: Session):
        self.db = db

    def daily_workers(self, start: date, end: date, with_amounts: bool) -> bytes:
        book = Workbook(write_only=True)
        add_sheet(
            book,
            "Material given",
            ["Date", "Issue number", "Worker code", "Worker", "Product", "Size", "Material", "Quantity", "Unit"],
            self._given(start, end),
        )
        add_sheet(
            book,
            "Work done",
            ["Date", "Worker code", "Worker", "Product", "Size", "Type of work", "Pieces", "Unit"]
            + ["Rate", "Amount"] * with_amounts,
            self._work(start, end, with_amounts),
        )
        add_sheet(
            book,
            "Worker summary",
            ["Worker code", "Worker", "What", "Product", "Size", "Material or work", "Quantity", "Unit"]
            + ["Amount"] * with_amounts,
            self._summary(start, end, with_amounts),
        )
        return to_bytes(book)

    def monthly_salary(self, month: str) -> bytes:
        """Every worker who earned, was paid or was owed something, with the figures of the monthly slip."""
        start, end = _month(month)
        earned = self._totals(DailyWorkEntry, DailyWorkEntry.work_date, start, end).subquery()
        paid = (
            self._totals(WorkerPayment, WorkerPayment.payment_date, start, end)
            .where(WorkerPayment.cancelled_at.is_(None))
            .subquery()
        )
        rows = []
        for code, name, phone, *amounts in self.db.execute(
            select(Worker.worker_code, Worker.name, Worker.phone, earned.c.before, earned.c.month, paid.c.before, paid.c.month)
            .outerjoin(earned, earned.c.worker_id == Worker.id)
            .outerjoin(paid, paid.c.worker_id == Worker.id)
            .order_by(Worker.name, Worker.worker_code)
        ):
            earned_before, earned_now, paid_before, paid_now = (a or Decimal("0") for a in amounts)
            before = earned_before - paid_before
            if before or earned_now or paid_now:
                rows.append([code, name, phone, before, earned_now, paid_now, before + earned_now - paid_now])
        if rows:
            rows.append([None, "Total", None, *(sum(column) for column in list(zip(*rows))[3:])])
        book = Workbook(write_only=True)
        add_sheet(
            book,
            f"Salary {month}",
            ["Worker code", "Worker", "Phone", "Left from before", "Earned", "Paid", "Left to pay (minus is advance)"],
            rows,
        )
        return to_bytes(book)

    def worker_month(self, worker_id: uuid.UUID, month: str, with_amounts: bool) -> bytes:
        """What one worker did in a month: in totals, and day by day."""
        worker = self.db.get(Worker, worker_id)
        if not worker:
            raise HTTPException(status_code=404, detail="Worker not found.")
        start, end = _month(month)
        amounts = (DailyWorkEntry.applicable_rate, DailyWorkEntry.amount) if with_amounts else ()
        days = self.db.execute(
            select(
                DailyWorkEntry.work_date,
                Product.name,
                ProductSize.size_name,
                WorkType.name,
                DailyWorkEntry.quantity,
                DailyWorkEntry.unit,
                *amounts,
            )
            .join(Product, DailyWorkEntry.product_id == Product.id)
            .join(ProductSize, DailyWorkEntry.product_size_id == ProductSize.id)
            .join(WorkType, DailyWorkEntry.work_type_id == WorkType.id)
            .where(DailyWorkEntry.worker_id == worker_id, DailyWorkEntry.work_date >= start, DailyWorkEntry.work_date < end)
            .order_by(DailyWorkEntry.work_date, Product.name, ProductSize.size_name, WorkType.name)
        ).all()
        sums: Dict[tuple, list] = {}
        for _, product, size, work, quantity, unit, *money in days:
            line = sums.setdefault((product, size, work, unit), [Decimal("0"), Decimal("0")])
            line[0] += quantity
            line[1] += money[1] if with_amounts else 0
        totals = [
            [product, size, work, pieces, unit] + [amount] * with_amounts
            for (product, size, work, unit), (pieces, amount) in sorted(sums.items())
        ]
        if totals and with_amounts:
            # Pieces are not added up, because the same piece passes through several types of work
            totals.append(["Total", None, None, None, None, sum(row[5] for row in totals)])
        book = Workbook(write_only=True)
        add_sheet(
            book,
            "Month total",
            ["Product", "Size", "Type of work", "Pieces", "Unit"] + ["Amount"] * with_amounts,
            totals,
            above=f"{worker.name} ({worker.worker_code}), {month}",
        )
        add_sheet(
            book,
            "Day by day",
            ["Date", "Product", "Size", "Type of work", "Pieces", "Unit"] + ["Rate", "Amount"] * with_amounts,
            days,
        )
        return to_bytes(book)

    @staticmethod
    def _totals(model, day, start: date, end: date):
        """Each worker's amounts before the month, and in it."""
        return (
            select(
                model.worker_id,
                func.sum(case((day < start, model.amount), else_=0)).label("before"),
                func.sum(case((day >= start, model.amount), else_=0)).label("month"),
            )
            .where(day < end)
            .group_by(model.worker_id)
        )

    def _given(self, start: date, end: date):
        return self.db.execute(
            select(
                MaterialIssue.issue_date,
                MaterialIssue.issue_number,
                Worker.worker_code,
                Worker.name,
                Product.name,
                ProductSize.size_name,
                Component.name,
                MaterialIssueItem.quantity_issued,
                MaterialIssueItem.unit,
            )
            .join(MaterialIssueItem, MaterialIssueItem.material_issue_id == MaterialIssue.id)
            .join(Worker, MaterialIssue.worker_id == Worker.id)
            .join(Product, MaterialIssue.product_id == Product.id)
            .join(ProductSize, MaterialIssue.product_size_id == ProductSize.id)
            .join(Component, MaterialIssueItem.component_id == Component.id)
            .where(MaterialIssue.issue_date.between(start, end))
            .order_by(MaterialIssue.issue_date, MaterialIssue.created_at, MaterialIssue.issue_number, Component.name)
        )

    def _work(self, start: date, end: date, with_amounts: bool):
        amounts = (DailyWorkEntry.applicable_rate, DailyWorkEntry.amount) if with_amounts else ()
        return self.db.execute(
            select(
                DailyWorkEntry.work_date,
                Worker.worker_code,
                Worker.name,
                Product.name,
                ProductSize.size_name,
                WorkType.name,
                DailyWorkEntry.quantity,
                DailyWorkEntry.unit,
                *amounts,
            )
            .join(Worker, DailyWorkEntry.worker_id == Worker.id)
            .join(Product, DailyWorkEntry.product_id == Product.id)
            .join(ProductSize, DailyWorkEntry.product_size_id == ProductSize.id)
            .join(WorkType, DailyWorkEntry.work_type_id == WorkType.id)
            .where(DailyWorkEntry.work_date.between(start, end))
            .order_by(DailyWorkEntry.work_date, DailyWorkEntry.created_at, Worker.name, WorkType.name)
        )

    def _summary(self, start: date, end: date, with_amounts: bool) -> Iterator[list]:
        for worker in DailyReportService(self.db).workers(start, end, with_amounts):
            lines = [("Given", line.component_name, line, None) for line in worker.given]
            lines += [("Work", line.work_type_name, line, line.amount) for line in worker.work]
            lines += [
                (what, line.component_name, line, None)
                for kind, what in MOVED.items()
                for line in worker.moved
                if line.movement_type == kind
            ]
            for what, name, line, amount in lines:
                row = [worker.worker_code, worker.worker_name, what, line.product_name, line.size_name, name]
                yield row + [line.quantity, line.unit] + [amount] * with_amounts
