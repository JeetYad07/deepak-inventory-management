import uuid
from datetime import date
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.daily_work import DailyWorkEntry, WorkerPayment
from app.models.inventory import (
    ComponentStock,
    MaterialIssue,
    MaterialIssueItem,
)
from app.models.master_data import (
    Component,
    Product,
    ProductSize,
    WorkType,
    Worker,
)
from app.models.production import PackingRecord, ProductionBatch, QualityRecord
from app.schemas.reports import (
    DailyProductionSummaryItem,
    InventoryReportItem,
    MonthlyProductionSummaryItem,
    OperationWiseWorkItem,
    PackingReportItem,
    SizeWiseProductionItem,
    WorkerEarningsSummaryItem,
    WorkerHeldStockReportItem,
    WorkerWiseWorkItem,
)


class ReportsService:
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _quality_per_batch():
        """One row per production batch, so joining it never repeats a batch."""
        ranked = select(
            QualityRecord.production_batch_id,
            QualityRecord.accepted_quantity,
            QualityRecord.rejected_quantity,
            QualityRecord.pending_inspection_quantity,
            func.row_number()
            .over(
                partition_by=QualityRecord.production_batch_id,
                order_by=(QualityRecord.created_at.desc(), QualityRecord.id),
            )
            .label("newest_first"),
        ).subquery()
        return (
            select(
                ranked.c.production_batch_id,
                func.sum(ranked.c.accepted_quantity).label("accepted"),
                func.sum(ranked.c.rejected_quantity).label("rejected"),
                func.sum(
                    case((ranked.c.newest_first == 1, ranked.c.pending_inspection_quantity), else_=0)
                ).label("pending"),
            )
            .group_by(ranked.c.production_batch_id)
            .subquery()
        )

    def get_daily_production(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        product_id: Optional[uuid.UUID] = None,
        product_size_id: Optional[uuid.UUID] = None,
    ) -> List[DailyProductionSummaryItem]:
        quality = self._quality_per_batch()
        stmt = (
            select(
                ProductionBatch.production_date,
                ProductionBatch.product_id,
                Product.name.label("product_name"),
                ProductionBatch.product_size_id,
                ProductSize.size_name.label("size_name"),
                func.count(ProductionBatch.id).label("total_batches"),
                func.coalesce(func.sum(ProductionBatch.total_produced_quantity), Decimal("0.000")).label("total_produced"),
                func.coalesce(func.sum(quality.c.accepted), Decimal("0.000")).label("total_accepted"),
                func.coalesce(func.sum(quality.c.rejected), Decimal("0.000")).label("total_rejected"),
                func.coalesce(func.sum(quality.c.pending), Decimal("0.000")).label("total_pending"),
            )
            .join(Product, ProductionBatch.product_id == Product.id)
            .join(ProductSize, ProductionBatch.product_size_id == ProductSize.id)
            .outerjoin(quality, ProductionBatch.id == quality.c.production_batch_id)
            .group_by(
                ProductionBatch.production_date,
                ProductionBatch.product_id,
                Product.name,
                ProductionBatch.product_size_id,
                ProductSize.size_name,
            )
            .order_by(ProductionBatch.production_date.desc())
        )
        if start_date:
            stmt = stmt.where(ProductionBatch.production_date >= start_date)
        if end_date:
            stmt = stmt.where(ProductionBatch.production_date <= end_date)
        if product_id:
            stmt = stmt.where(ProductionBatch.product_id == product_id)
        if product_size_id:
            stmt = stmt.where(ProductionBatch.product_size_id == product_size_id)

        rows = self.db.execute(stmt).all()
        return [
            DailyProductionSummaryItem(
                production_date=r.production_date,
                product_id=r.product_id,
                product_name=r.product_name,
                product_size_id=r.product_size_id,
                size_name=r.size_name,
                total_batches=r.total_batches,
                total_produced_quantity=r.total_produced,
                total_accepted_quantity=r.total_accepted,
                total_rejected_quantity=r.total_rejected,
                total_pending_quantity=r.total_pending,
            )
            for r in rows
        ]

    def get_monthly_production(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        product_id: Optional[uuid.UUID] = None,
    ) -> List[MonthlyProductionSummaryItem]:
        # Fetch batches and aggregate month in Python to ensure complete cross-database compatibility
        stmt = (
            select(
                ProductionBatch.production_date,
                ProductionBatch.product_id,
                Product.name.label("product_name"),
                ProductionBatch.total_produced_quantity,
                func.coalesce(func.sum(QualityRecord.accepted_quantity), Decimal("0.000")).label("accepted"),
                func.coalesce(func.sum(QualityRecord.rejected_quantity), Decimal("0.000")).label("rejected"),
            )
            .join(Product, ProductionBatch.product_id == Product.id)
            .outerjoin(QualityRecord, ProductionBatch.id == QualityRecord.production_batch_id)
            .group_by(
                ProductionBatch.id,
                ProductionBatch.production_date,
                ProductionBatch.product_id,
                Product.name,
                ProductionBatch.total_produced_quantity,
            )
            .order_by(ProductionBatch.production_date.desc())
        )
        if start_date:
            stmt = stmt.where(ProductionBatch.production_date >= start_date)
        if end_date:
            stmt = stmt.where(ProductionBatch.production_date <= end_date)
        if product_id:
            stmt = stmt.where(ProductionBatch.product_id == product_id)

        rows = self.db.execute(stmt).all()
        aggregated: dict = {}
        for r in rows:
            month_key = r.production_date.strftime("%Y-%m")
            agg_key = (month_key, r.product_id, r.product_name)
            if agg_key not in aggregated:
                aggregated[agg_key] = {
                    "total_batches": 0,
                    "produced": Decimal("0.000"),
                    "accepted": Decimal("0.000"),
                    "rejected": Decimal("0.000"),
                }
            aggregated[agg_key]["total_batches"] += 1
            aggregated[agg_key]["produced"] += r.total_produced_quantity
            aggregated[agg_key]["accepted"] += r.accepted
            aggregated[agg_key]["rejected"] += r.rejected

        return [
            MonthlyProductionSummaryItem(
                month=key[0],
                product_id=key[1],
                product_name=key[2],
                total_batches=vals["total_batches"],
                total_produced_quantity=vals["produced"],
                total_accepted_quantity=vals["accepted"],
                total_rejected_quantity=vals["rejected"],
            )
            for key, vals in sorted(aggregated.items(), key=lambda x: x[0][0], reverse=True)
        ]

    def get_size_wise_production(
        self,
        product_id: Optional[uuid.UUID] = None,
        product_size_id: Optional[uuid.UUID] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[SizeWiseProductionItem]:
        quality = self._quality_per_batch()
        stmt = (
            select(
                ProductionBatch.product_id,
                Product.name.label("product_name"),
                ProductionBatch.product_size_id,
                ProductSize.size_name.label("size_name"),
                func.count(ProductionBatch.id).label("total_batches"),
                func.coalesce(func.sum(ProductionBatch.total_produced_quantity), Decimal("0.000")).label("total_produced"),
                func.coalesce(func.sum(quality.c.accepted), Decimal("0.000")).label("total_accepted"),
                func.coalesce(func.sum(quality.c.rejected), Decimal("0.000")).label("total_rejected"),
            )
            .join(Product, ProductionBatch.product_id == Product.id)
            .join(ProductSize, ProductionBatch.product_size_id == ProductSize.id)
            .outerjoin(quality, ProductionBatch.id == quality.c.production_batch_id)
            .group_by(
                ProductionBatch.product_id,
                Product.name,
                ProductionBatch.product_size_id,
                ProductSize.size_name,
            )
            .order_by(Product.name, ProductSize.size_name)
        )
        if product_id:
            stmt = stmt.where(ProductionBatch.product_id == product_id)
        if product_size_id:
            stmt = stmt.where(ProductionBatch.product_size_id == product_size_id)
        if start_date:
            stmt = stmt.where(ProductionBatch.production_date >= start_date)
        if end_date:
            stmt = stmt.where(ProductionBatch.production_date <= end_date)

        rows = self.db.execute(stmt).all()
        return [
            SizeWiseProductionItem(
                product_id=r.product_id,
                product_name=r.product_name,
                product_size_id=r.product_size_id,
                size_name=r.size_name,
                total_batches=r.total_batches,
                total_produced_quantity=r.total_produced,
                total_accepted_quantity=r.total_accepted,
                total_rejected_quantity=r.total_rejected,
            )
            for r in rows
        ]

    def get_worker_wise_work(
        self,
        worker_id: Optional[uuid.UUID] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[WorkerWiseWorkItem]:
        stmt = (
            select(
                Worker.id.label("worker_id"),
                Worker.worker_code,
                Worker.name.label("worker_name"),
                func.count(DailyWorkEntry.id).label("total_entries"),
                func.coalesce(func.sum(DailyWorkEntry.quantity), Decimal("0.000")).label("total_quantity"),
                func.coalesce(func.sum(DailyWorkEntry.amount), Decimal("0.00")).label("total_earnings"),
            )
            .join(DailyWorkEntry, Worker.id == DailyWorkEntry.worker_id)
            .group_by(Worker.id, Worker.worker_code, Worker.name)
            .order_by(Worker.name)
        )
        if worker_id:
            stmt = stmt.where(Worker.id == worker_id)
        if start_date:
            stmt = stmt.where(DailyWorkEntry.work_date >= start_date)
        if end_date:
            stmt = stmt.where(DailyWorkEntry.work_date <= end_date)

        rows = self.db.execute(stmt).all()
        return [
            WorkerWiseWorkItem(
                worker_id=r.worker_id,
                worker_code=r.worker_code,
                worker_name=r.worker_name,
                total_entries=r.total_entries,
                total_quantity=r.total_quantity,
                total_earnings=r.total_earnings,
            )
            for r in rows
        ]

    def get_operation_wise_work(
        self,
        work_type_id: Optional[uuid.UUID] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[OperationWiseWorkItem]:
        stmt = (
            select(
                WorkType.id.label("work_type_id"),
                WorkType.code.label("work_type_code"),
                WorkType.name.label("work_type_name"),
                func.count(DailyWorkEntry.id).label("total_entries"),
                func.coalesce(func.sum(DailyWorkEntry.quantity), Decimal("0.000")).label("total_quantity"),
                func.coalesce(func.sum(DailyWorkEntry.amount), Decimal("0.00")).label("total_amount"),
            )
            .join(DailyWorkEntry, WorkType.id == DailyWorkEntry.work_type_id)
            .group_by(WorkType.id, WorkType.code, WorkType.name)
            .order_by(WorkType.name)
        )
        if work_type_id:
            stmt = stmt.where(WorkType.id == work_type_id)
        if start_date:
            stmt = stmt.where(DailyWorkEntry.work_date >= start_date)
        if end_date:
            stmt = stmt.where(DailyWorkEntry.work_date <= end_date)

        rows = self.db.execute(stmt).all()
        return [
            OperationWiseWorkItem(
                work_type_id=r.work_type_id,
                work_type_code=r.work_type_code,
                work_type_name=r.work_type_name,
                total_entries=r.total_entries,
                total_quantity=r.total_quantity,
                total_amount=r.total_amount,
            )
            for r in rows
        ]

    def get_inventory_report(
        self,
        product_id: Optional[uuid.UUID] = None,
        product_size_id: Optional[uuid.UUID] = None,
        component_id: Optional[uuid.UUID] = None,
    ) -> List[InventoryReportItem]:
        stmt = (
            select(
                ComponentStock.product_id,
                Product.name.label("product_name"),
                ComponentStock.product_size_id,
                ProductSize.size_name.label("size_name"),
                ComponentStock.component_id,
                Component.name.label("component_name"),
                ComponentStock.quantity.label("available_stock"),
                ComponentStock.unit,
            )
            .join(Product, ComponentStock.product_id == Product.id)
            .join(ProductSize, ComponentStock.product_size_id == ProductSize.id)
            .join(Component, ComponentStock.component_id == Component.id)
            .order_by(Product.name, ProductSize.size_name, Component.name)
        )
        if product_id:
            stmt = stmt.where(ComponentStock.product_id == product_id)
        if product_size_id:
            stmt = stmt.where(ComponentStock.product_size_id == product_size_id)
        if component_id:
            stmt = stmt.where(ComponentStock.component_id == component_id)

        rows = self.db.execute(stmt).all()
        return [
            InventoryReportItem(
                product_id=r.product_id,
                product_name=r.product_name,
                product_size_id=r.product_size_id,
                size_name=r.size_name,
                component_id=r.component_id,
                component_name=r.component_name,
                available_stock=r.available_stock,
                unit=r.unit,
            )
            for r in rows
        ]

    def get_worker_held_stock(
        self,
        worker_id: Optional[uuid.UUID] = None,
    ) -> List[WorkerHeldStockReportItem]:
        stmt = (
            select(
                Worker.id.label("worker_id"),
                Worker.name.label("worker_name"),
                MaterialIssue.product_id,
                Product.name.label("product_name"),
                MaterialIssue.product_size_id,
                ProductSize.size_name.label("size_name"),
                MaterialIssueItem.component_id,
                Component.name.label("component_name"),
                func.sum(MaterialIssueItem.quantity_issued).label("total_issued"),
                func.sum(MaterialIssueItem.quantity_returned).label("total_returned"),
                func.sum(MaterialIssueItem.quantity_consumed).label("total_consumed"),
                func.sum(MaterialIssueItem.quantity_scrapped).label("total_scrapped"),
                MaterialIssueItem.unit,
            )
            .join(MaterialIssue, Worker.id == MaterialIssue.worker_id)
            .join(MaterialIssueItem, MaterialIssue.id == MaterialIssueItem.material_issue_id)
            .join(Product, MaterialIssue.product_id == Product.id)
            .join(ProductSize, MaterialIssue.product_size_id == ProductSize.id)
            .join(Component, MaterialIssueItem.component_id == Component.id)
            .group_by(
                Worker.id,
                Worker.name,
                MaterialIssue.product_id,
                Product.name,
                MaterialIssue.product_size_id,
                ProductSize.size_name,
                MaterialIssueItem.component_id,
                Component.name,
                MaterialIssueItem.unit,
            )
            .order_by(Worker.name, Product.name, Component.name)
        )
        if worker_id:
            stmt = stmt.where(Worker.id == worker_id)

        rows = self.db.execute(stmt).all()
        results: List[WorkerHeldStockReportItem] = []
        for r in rows:
            outstanding = r.total_issued - r.total_returned - r.total_consumed - r.total_scrapped
            if outstanding > 0:
                results.append(
                    WorkerHeldStockReportItem(
                        worker_id=r.worker_id,
                        worker_name=r.worker_name,
                        product_id=r.product_id,
                        product_name=r.product_name,
                        product_size_id=r.product_size_id,
                        size_name=r.size_name,
                        component_id=r.component_id,
                        component_name=r.component_name,
                        total_issued=r.total_issued,
                        total_returned=r.total_returned,
                        total_consumed=r.total_consumed,
                        total_scrapped=r.total_scrapped,
                        outstanding_quantity=outstanding,
                        unit=r.unit,
                    )
                )
        return results

    def get_packing_report(
        self,
        product_id: Optional[uuid.UUID] = None,
        product_size_id: Optional[uuid.UUID] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[PackingReportItem]:
        stmt = (
            select(
                PackingRecord.packing_date,
                PackingRecord.product_id,
                Product.name.label("product_name"),
                PackingRecord.product_size_id,
                ProductSize.size_name.label("size_name"),
                func.count(PackingRecord.id).label("total_records"),
                func.sum(PackingRecord.number_of_bags).label("total_bags"),
                func.sum(PackingRecord.total_packed_weight_kg).label("total_weight"),
            )
            .join(Product, PackingRecord.product_id == Product.id)
            .join(ProductSize, PackingRecord.product_size_id == ProductSize.id)
            .group_by(
                PackingRecord.packing_date,
                PackingRecord.product_id,
                Product.name,
                PackingRecord.product_size_id,
                ProductSize.size_name,
            )
            .order_by(PackingRecord.packing_date.desc())
        )
        if product_id:
            stmt = stmt.where(PackingRecord.product_id == product_id)
        if product_size_id:
            stmt = stmt.where(PackingRecord.product_size_id == product_size_id)
        if start_date:
            stmt = stmt.where(PackingRecord.packing_date >= start_date)
        if end_date:
            stmt = stmt.where(PackingRecord.packing_date <= end_date)

        rows = self.db.execute(stmt).all()
        return [
            PackingReportItem(
                packing_date=r.packing_date,
                product_id=r.product_id,
                product_name=r.product_name,
                product_size_id=r.product_size_id,
                size_name=r.size_name,
                total_records=r.total_records,
                total_bags=r.total_bags,
                total_weight_kg=r.total_weight,
            )
            for r in rows
        ]

    def get_worker_earnings_report(
        self,
        worker_id: Optional[uuid.UUID] = None,
    ) -> List[WorkerEarningsSummaryItem]:
        # Summed per worker before joining, so entries and payments never multiply each other
        earned = (
            select(DailyWorkEntry.worker_id, func.sum(DailyWorkEntry.amount).label("total"))
            .group_by(DailyWorkEntry.worker_id)
        )
        paid = (
            select(WorkerPayment.worker_id, func.sum(WorkerPayment.amount).label("total"))
            .where(WorkerPayment.cancelled_at.is_(None))
            .group_by(WorkerPayment.worker_id)
        )
        if worker_id:
            earned = earned.where(DailyWorkEntry.worker_id == worker_id)
            paid = paid.where(WorkerPayment.worker_id == worker_id)
        earned, paid = earned.subquery(), paid.subquery()

        stmt = (
            select(
                Worker.id,
                Worker.worker_code,
                Worker.name,
                func.coalesce(earned.c.total, Decimal("0.00")).label("total_earned"),
                func.coalesce(paid.c.total, Decimal("0.00")).label("total_paid"),
            )
            .outerjoin(earned, Worker.id == earned.c.worker_id)
            .outerjoin(paid, Worker.id == paid.c.worker_id)
            .order_by(Worker.name, Worker.id)
        )
        if worker_id:
            stmt = stmt.where(Worker.id == worker_id)

        return [
            WorkerEarningsSummaryItem(
                worker_id=r.id,
                worker_code=r.worker_code,
                worker_name=r.name,
                total_earned=r.total_earned,
                total_paid=r.total_paid,
                outstanding_balance=r.total_earned - r.total_paid,
            )
            for r in self.db.execute(stmt)
        ]
