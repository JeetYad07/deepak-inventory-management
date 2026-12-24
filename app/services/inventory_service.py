import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.inventory import (
    AdjustmentStatus,
    ComponentStock,
    MaterialIssue,
    MaterialIssueItem,
    MaterialMovementType,
    MaterialReturn,
    MaterialReturnItem,
    ProcessingBatch,
    ProcessingOutput,
    SegregationBatch,
    SegregationItem,
    SegregationStatus,
    StockAdjustment,
    StockTransaction,
    StockTransactionType,
)
from app.models.master_data import Component, Product, ProductSize, Worker, WorkerStatus
from app.models.user import User, UserRole
from app.repositories.inventory import (
    MaterialIssueRepository,
    ProcessingRepository,
    SegregationRepository,
    StockAdjustmentRepository,
    StockRepository,
)
from app.schemas.inventory import (
    MaterialIssueCreate,
    MaterialReturnCreate,
    ProcessingBatchCreate,
    ProcessingOutputCreate,
    SegregationBatchCreate,
    StockAdjustmentCreate,
    WorkerBalanceItem,
    WorkerMaterialBalanceResponse,
)


class InventoryService:
    def __init__(self, db: Session):
        self.db = db
        self.processing_repo = ProcessingRepository(db)
        self.segregation_repo = SegregationRepository(db)
        self.stock_repo = StockRepository(db)
        self.issue_repo = MaterialIssueRepository(db)
        self.adjustment_repo = StockAdjustmentRepository(db)

    @staticmethod
    def _resolve_unit(requested: Optional[str], expected: str, name: str) -> str:
        """Quantities are never converted, so a unit other than the stocked one is refused."""
        if requested is not None and requested.strip().upper() != expected.upper():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unit '{requested}' does not match the unit '{expected}' used for '{name}'."
            )
        return expected.upper()

    # =========================================================================
    # Machine Processing
    # =========================================================================
    def create_processing_batch(self, data: ProcessingBatchCreate, user_id: uuid.UUID) -> ProcessingBatch:
        # Validate unique batch number
        existing = self.processing_repo.get_by_batch_number(data.batch_number)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Processing batch '{data.batch_number}' already exists."
            )
        # Validate product
        product = self.db.get(Product, data.product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Product not found.")
        if data.product_size_id:
            size = self.db.get(ProductSize, data.product_size_id)
            if not size or size.product_id != data.product_id:
                raise HTTPException(status_code=400, detail="Invalid product size for this product.")

        batch = ProcessingBatch(
            batch_number=data.batch_number.strip(),
            product_id=data.product_id,
            product_size_id=data.product_size_id,
            raw_material_input_kg=data.raw_material_input_kg,
            processing_date=data.processing_date,
            remarks=data.remarks,
            created_by_id=user_id,
        )
        self.db.add(batch)
        self.db.flush()

        for out_in in data.outputs:
            comp = self.db.get(Component, out_in.component_id)
            if not comp:
                raise HTTPException(status_code=404, detail=f"Component {out_in.component_id} not found.")
            out_obj = ProcessingOutput(
                batch_id=batch.id,
                component_id=out_in.component_id,
                quantity=out_in.quantity,
                unit=out_in.unit.upper(),
                remarks=out_in.remarks,
            )
            self.db.add(out_obj)

        self.db.commit()
        return self.processing_repo.get_with_outputs(batch.id)

    def add_processing_outputs(self, batch_id: uuid.UUID, outputs: List[ProcessingOutputCreate]) -> ProcessingBatch:
        batch = self.processing_repo.get_with_outputs(batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="Processing batch not found.")

        for out_in in outputs:
            comp = self.db.get(Component, out_in.component_id)
            if not comp:
                raise HTTPException(status_code=404, detail=f"Component {out_in.component_id} not found.")
            out_obj = ProcessingOutput(
                batch_id=batch.id,
                component_id=out_in.component_id,
                quantity=out_in.quantity,
                unit=out_in.unit.upper(),
                remarks=out_in.remarks,
            )
            self.db.add(out_obj)

        self.db.commit()
        return self.processing_repo.get_with_outputs(batch.id)

    def get_processing_batch(self, batch_id: uuid.UUID) -> ProcessingBatch:
        batch = self.processing_repo.get_with_outputs(batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="Processing batch not found.")
        return batch

    def list_processing_batches(self, skip: int = 0, limit: int = 100) -> List[ProcessingBatch]:
        return self.processing_repo.get_all_with_outputs(skip=skip, limit=limit)

    # =========================================================================
    # Segregation
    # =========================================================================
    def create_segregation_batch(self, data: SegregationBatchCreate, supervisor_id: uuid.UUID) -> SegregationBatch:
        existing = self.segregation_repo.get_by_batch_number(data.batch_number)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Segregation batch '{data.batch_number}' already exists."
            )
        if data.processing_batch_id:
            pb = self.processing_repo.get(data.processing_batch_id)
            if not pb:
                raise HTTPException(status_code=404, detail="Processing batch not found.")

        batch = SegregationBatch(
            batch_number=data.batch_number.strip(),
            processing_batch_id=data.processing_batch_id,
            segregation_date=data.segregation_date,
            supervisor_id=supervisor_id,
            status=SegregationStatus.DRAFT,
            remarks=data.remarks,
        )
        self.db.add(batch)
        self.db.flush()

        for item_in in data.items:
            prod = self.db.get(Product, item_in.product_id)
            if not prod:
                raise HTTPException(status_code=404, detail=f"Product {item_in.product_id} not found.")
            size = self.db.get(ProductSize, item_in.product_size_id)
            if not size or size.product_id != item_in.product_id:
                raise HTTPException(status_code=400, detail="Invalid product size.")
            comp = self.db.get(Component, item_in.component_id)
            if not comp:
                raise HTTPException(status_code=404, detail=f"Component {item_in.component_id} not found.")

            item = SegregationItem(
                segregation_batch_id=batch.id,
                product_id=item_in.product_id,
                product_size_id=item_in.product_size_id,
                component_id=item_in.component_id,
                quantity=item_in.quantity,
                unit=self._resolve_unit(item_in.unit, comp.default_unit, comp.name),
                remarks=item_in.remarks,
            )
            self.db.add(item)

        self.db.commit()
        return self.segregation_repo.get_with_items(batch.id)

    def confirm_segregation_batch(self, batch_id: uuid.UUID, user_id: uuid.UUID) -> SegregationBatch:
        # Locked so that simultaneous confirmations cannot post the stock twice
        batch = self.segregation_repo.get_for_update(batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="Segregation batch not found.")

        if batch.status == SegregationStatus.CONFIRMED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Segregation batch is already confirmed. Duplicate inventory posting prevented."
            )

        # Update batch state
        batch.status = SegregationStatus.CONFIRMED
        batch.confirmed_at = datetime.now(timezone.utc)
        batch.confirmed_by_id = user_id

        # Atomic inventory updates, locking stock rows in a fixed order to avoid deadlocks
        for item in sorted(batch.items, key=lambda i: (i.product_size_id, i.component_id)):
            stock = self.stock_repo.get_or_create_stock(
                product_id=item.product_id,
                product_size_id=item.product_size_id,
                component_id=item.component_id,
                unit=item.unit,
                for_update=True,
            )
            self._resolve_unit(item.unit, stock.unit, f"stock for batch {batch.batch_number}")
            stock.quantity += item.quantity
            self.stock_repo.record_stock_transaction(
                transaction_type=StockTransactionType.SEGREGATION_OUTPUT,
                product_id=item.product_id,
                product_size_id=item.product_size_id,
                component_id=item.component_id,
                quantity_delta=item.quantity,
                balance_after=stock.quantity,
                unit=item.unit,
                reference_type="SEGREGATION_BATCH",
                reference_id=batch.id,
                created_by_id=user_id,
                remarks=f"Segregation Batch {batch.batch_number}",
            )

        self.db.commit()
        return self.segregation_repo.get_with_items(batch.id)

    def get_segregation_batch(self, batch_id: uuid.UUID) -> SegregationBatch:
        batch = self.segregation_repo.get_with_items(batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="Segregation batch not found.")
        return batch

    def list_segregation_batches(self, skip: int = 0, limit: int = 100) -> List[SegregationBatch]:
        return self.segregation_repo.get_all_with_items(skip=skip, limit=limit)

    # =========================================================================
    # Material Issues & Returns
    # =========================================================================
    def create_material_issue(self, data: MaterialIssueCreate, supervisor_id: uuid.UUID) -> MaterialIssue:
        existing = self.issue_repo.get_by_issue_number(data.issue_number)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Material issue '{data.issue_number}' already exists."
            )

        worker = self.db.get(Worker, data.worker_id)
        if not worker:
            raise HTTPException(status_code=404, detail="Worker not found.")
        if worker.status != WorkerStatus.ACTIVE:
            raise HTTPException(status_code=400, detail="Cannot issue material to an inactive worker.")

        product = self.db.get(Product, data.product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Product not found.")
        size = self.db.get(ProductSize, data.product_size_id)
        if not size or size.product_id != data.product_id:
            raise HTTPException(status_code=400, detail="Invalid product size.")

        issue = MaterialIssue(
            issue_number=data.issue_number.strip(),
            worker_id=data.worker_id,
            product_id=data.product_id,
            product_size_id=data.product_size_id,
            issue_date=data.issue_date,
            supervisor_id=supervisor_id,
            remarks=data.remarks,
        )
        self.db.add(issue)
        self.db.flush()

        # Stock rows are locked in a fixed order to avoid deadlocks
        for item_in in sorted(data.items, key=lambda i: i.component_id):
            comp = self.db.get(Component, item_in.component_id)
            if not comp:
                raise HTTPException(status_code=404, detail=f"Component {item_in.component_id} not found.")
            comp_name = comp.name

            # Row lock stock
            stock = self.stock_repo.get_or_create_stock(
                product_id=data.product_id,
                product_size_id=data.product_size_id,
                component_id=item_in.component_id,
                unit=comp.default_unit,
                for_update=True,
            )
            unit = self._resolve_unit(item_in.unit, stock.unit, comp_name)

            if stock.quantity < item_in.quantity_issued:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Insufficient warehouse stock for component '{comp_name}'. Available: {stock.quantity}, Requested: {item_in.quantity_issued}"
                )

            # Deduct warehouse stock
            stock.quantity -= item_in.quantity_issued

            # Record item
            issue_item = MaterialIssueItem(
                material_issue_id=issue.id,
                component_id=item_in.component_id,
                quantity_issued=item_in.quantity_issued,
                quantity_returned=Decimal("0.000"),
                quantity_consumed=Decimal("0.000"),
                quantity_scrapped=Decimal("0.000"),
                unit=unit,
            )
            self.db.add(issue_item)

            # Record stock transaction
            self.stock_repo.record_stock_transaction(
                transaction_type=StockTransactionType.ISSUE_TO_WORKER,
                product_id=data.product_id,
                product_size_id=data.product_size_id,
                component_id=item_in.component_id,
                quantity_delta=-item_in.quantity_issued,
                balance_after=stock.quantity,
                unit=unit,
                reference_type="MATERIAL_ISSUE",
                reference_id=issue.id,
                created_by_id=supervisor_id,
                remarks=f"Material Issue {issue.issue_number} to worker {worker.name}",
            )

        self.db.commit()
        return self.issue_repo.get_with_items(issue.id)

    def record_material_returns(
        self,
        issue_id: uuid.UUID,
        data: MaterialReturnCreate,
        supervisor_id: uuid.UUID
    ) -> MaterialReturn:
        # Locked so that simultaneous returns see each other's quantities
        issue = self.issue_repo.get_for_update(issue_id)
        if not issue:
            raise HTTPException(status_code=404, detail="Material issue not found.")

        # Check return number uniqueness
        existing_ret = self.db.scalars(
            select(MaterialReturn).where(MaterialReturn.return_number == data.return_number.strip())
        ).first()
        if existing_ret:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Return number '{data.return_number}' already exists."
            )

        ret_batch = MaterialReturn(
            return_number=data.return_number.strip(),
            material_issue_id=issue.id,
            return_date=data.return_date,
            supervisor_id=supervisor_id,
            remarks=data.remarks,
        )
        self.db.add(ret_batch)
        self.db.flush()

        issue_items = {item.id: item for item in issue.items}
        for ret_item_in in data.items:
            if ret_item_in.material_issue_item_id not in issue_items:
                raise HTTPException(
                    status_code=404,
                    detail=f"Issue item {ret_item_in.material_issue_item_id} not found in this issue."
                )

        # Stock rows are locked in a fixed order to avoid deadlocks
        for ret_item_in in sorted(
            data.items, key=lambda i: issue_items[i.material_issue_item_id].component_id
        ):
            issue_item = issue_items[ret_item_in.material_issue_item_id]
            unit = self._resolve_unit(ret_item_in.unit, issue_item.unit, f"issue {issue.issue_number}")
            outstanding = issue_item.outstanding_quantity
            if ret_item_in.quantity > outstanding:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot process {ret_item_in.movement_type.value} of {ret_item_in.quantity}. Outstanding balance is only {outstanding}."
                )

            # Apply movements
            if ret_item_in.movement_type == MaterialMovementType.RETURN:
                issue_item.quantity_returned += ret_item_in.quantity
                # Increase warehouse stock
                stock = self.stock_repo.get_or_create_stock(
                    product_id=issue.product_id,
                    product_size_id=issue.product_size_id,
                    component_id=issue_item.component_id,
                    unit=issue_item.unit,
                    for_update=True,
                )
                stock.quantity += ret_item_in.quantity
                self.stock_repo.record_stock_transaction(
                    transaction_type=StockTransactionType.RETURN_FROM_WORKER,
                    product_id=issue.product_id,
                    product_size_id=issue.product_size_id,
                    component_id=issue_item.component_id,
                    quantity_delta=ret_item_in.quantity,
                    balance_after=stock.quantity,
                    unit=issue_item.unit,
                    reference_type="MATERIAL_RETURN",
                    reference_id=ret_batch.id,
                    created_by_id=supervisor_id,
                    remarks=f"Material return {ret_batch.return_number} from worker",
                )
            elif ret_item_in.movement_type == MaterialMovementType.CONSUMPTION:
                issue_item.quantity_consumed += ret_item_in.quantity
            elif ret_item_in.movement_type == MaterialMovementType.SCRAP:
                issue_item.quantity_scrapped += ret_item_in.quantity

            ret_item = MaterialReturnItem(
                material_return_id=ret_batch.id,
                material_issue_item_id=issue_item.id,
                movement_type=ret_item_in.movement_type,
                quantity=ret_item_in.quantity,
                unit=unit,
                remarks=ret_item_in.remarks,
            )
            self.db.add(ret_item)

        self.db.commit()
        return self.db.scalars(
            select(MaterialReturn)
            .options(joinedload(MaterialReturn.items))
            .where(MaterialReturn.id == ret_batch.id)
        ).unique().first()

    def get_material_issue(self, issue_id: uuid.UUID) -> MaterialIssue:
        issue = self.issue_repo.get_with_items(issue_id)
        if not issue:
            raise HTTPException(status_code=404, detail="Material issue not found.")
        return issue

    def list_material_issues(self, skip: int = 0, limit: int = 100, worker_id: Optional[uuid.UUID] = None) -> List[MaterialIssue]:
        return self.issue_repo.get_all_with_items(skip=skip, limit=limit, worker_id=worker_id)

    # =========================================================================
    # Worker Material Balance
    # =========================================================================
    def get_worker_material_balance(self, worker_id: uuid.UUID) -> WorkerMaterialBalanceResponse:
        worker = self.db.get(Worker, worker_id)
        if not worker:
            raise HTTPException(status_code=404, detail="Worker not found.")

        # Query all issues for this worker
        stmt = (
            select(MaterialIssue)
            .options(
                joinedload(MaterialIssue.items),
                joinedload(MaterialIssue.product),
                joinedload(MaterialIssue.product_size),
            )
            .where(MaterialIssue.worker_id == worker_id)
        )
        issues = list(self.db.scalars(stmt).unique().all())

        balance_items: List[WorkerBalanceItem] = []
        for issue in issues:
            for item in issue.items:
                if item.outstanding_quantity > 0:
                    comp = self.db.get(Component, item.component_id)
                    balance_items.append(
                        WorkerBalanceItem(
                            material_issue_id=issue.id,
                            material_issue_item_id=item.id,
                            product_id=issue.product_id,
                            product_name=issue.product.name if issue.product else "",
                            product_size_id=issue.product_size_id,
                            size_name=issue.product_size.size_name if issue.product_size else "",
                            component_id=item.component_id,
                            component_name=comp.name if comp else "",
                            issued=item.quantity_issued,
                            returned=item.quantity_returned,
                            consumed=item.quantity_consumed,
                            scrapped=item.quantity_scrapped,
                            outstanding=item.outstanding_quantity,
                            unit=item.unit,
                        )
                    )

        return WorkerMaterialBalanceResponse(
            worker_id=worker.id,
            worker_name=worker.name,
            total_outstanding_items=len(balance_items),
            items=balance_items,
        )

    # =========================================================================
    # Stock Adjustments
    # =========================================================================
    def request_stock_adjustment(self, data: StockAdjustmentCreate, requested_by_id: uuid.UUID) -> StockAdjustment:
        existing = self.adjustment_repo.get_by_number(data.adjustment_number)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Stock adjustment '{data.adjustment_number}' already exists."
            )
        # Check product, size, component
        prod = self.db.get(Product, data.product_id)
        if not prod:
            raise HTTPException(status_code=404, detail="Product not found.")
        size = self.db.get(ProductSize, data.product_size_id)
        if not size or size.product_id != data.product_id:
            raise HTTPException(status_code=400, detail="Invalid product size.")
        comp = self.db.get(Component, data.component_id)
        if not comp:
            raise HTTPException(status_code=404, detail="Component not found.")

        stock = self.stock_repo.get_stock(data.product_id, data.product_size_id, data.component_id)
        system_qty = stock.quantity if stock else Decimal("0.000")
        difference = data.physical_quantity - system_qty

        adj = StockAdjustment(
            adjustment_number=data.adjustment_number.strip(),
            product_id=data.product_id,
            product_size_id=data.product_size_id,
            component_id=data.component_id,
            system_quantity=system_qty,
            physical_quantity=data.physical_quantity,
            difference=difference,
            reason=data.reason.strip(),
            requested_by_id=requested_by_id,
            status=AdjustmentStatus.PENDING,
        )
        return self.adjustment_repo.create(adj)

    def approve_stock_adjustment(self, adjustment_id: uuid.UUID, current_user: User) -> StockAdjustment:
        adj = self.adjustment_repo.get_for_update(adjustment_id)
        if not adj:
            raise HTTPException(status_code=404, detail="Stock adjustment not found.")

        if adj.status != AdjustmentStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot approve adjustment in status '{adj.status.value}'."
            )

        # "A supervisor must not approve their own adjustment."
        # And only OWNER can approve adjustments.
        if current_user.role != UserRole.OWNER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the OWNER can approve stock adjustments."
            )

        if adj.requested_by_id == current_user.id and current_user.role != UserRole.OWNER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Supervisors cannot approve their own adjustment."
            )

        # Apply stock change
        stock = self.stock_repo.get_or_create_stock(
            product_id=adj.product_id,
            product_size_id=adj.product_size_id,
            component_id=adj.component_id,
            unit=self.db.get(Component, adj.component_id).default_unit,
            for_update=True,
        )

        new_quantity = stock.quantity + adj.difference
        if new_quantity < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Stock adjustment would result in negative stock ({new_quantity})."
            )

        stock.quantity = new_quantity
        tx_type = StockTransactionType.ADJUSTMENT_INCREASE if adj.difference >= 0 else StockTransactionType.ADJUSTMENT_DECREASE

        self.stock_repo.record_stock_transaction(
            transaction_type=tx_type,
            product_id=adj.product_id,
            product_size_id=adj.product_size_id,
            component_id=adj.component_id,
            quantity_delta=adj.difference,
            balance_after=stock.quantity,
            unit=stock.unit,
            reference_type="STOCK_ADJUSTMENT",
            reference_id=adj.id,
            created_by_id=current_user.id,
            remarks=f"Stock adjustment {adj.adjustment_number}: {adj.reason}",
        )

        adj.status = AdjustmentStatus.APPROVED
        adj.approved_by_id = current_user.id
        adj.actioned_at = datetime.now(timezone.utc)
        self.db.commit()
        return adj

    def reject_stock_adjustment(
        self,
        adjustment_id: uuid.UUID,
        current_user: User,
        rejection_reason: Optional[str] = None
    ) -> StockAdjustment:
        adj = self.adjustment_repo.get_for_update(adjustment_id)
        if not adj:
            raise HTTPException(status_code=404, detail="Stock adjustment not found.")

        if adj.status != AdjustmentStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot reject adjustment in status '{adj.status.value}'."
            )

        if current_user.role != UserRole.OWNER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the OWNER can reject stock adjustments."
            )

        adj.status = AdjustmentStatus.REJECTED
        adj.approved_by_id = current_user.id
        adj.actioned_at = datetime.now(timezone.utc)
        adj.rejection_reason = rejection_reason
        self.db.commit()
        return adj

    def list_adjustments(self, status: Optional[AdjustmentStatus] = None, skip: int = 0, limit: int = 100) -> List[StockAdjustment]:
        return self.adjustment_repo.list_adjustments(status=status, skip=skip, limit=limit)
