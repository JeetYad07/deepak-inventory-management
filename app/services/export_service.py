from datetime import date
from typing import Iterator

from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.daily_work import DailyWorkEntry
from app.models.inventory import MaterialIssue, MaterialIssueItem, MaterialMovementType
from app.models.master_data import Component, Product, ProductSize, Worker, WorkType
from app.services.daily_report_service import DailyReportService
from app.services.excel import add_sheet, to_bytes

MOVED = {
    MaterialMovementType.CONSUMPTION: "Used",
    MaterialMovementType.RETURN: "Returned",
    MaterialMovementType.SCRAP: "Scrap",
}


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
