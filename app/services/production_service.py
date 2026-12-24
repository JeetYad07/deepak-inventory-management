import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.master_data import Product, ProductSize
from app.models.production import (
    PackingRecord,
    ProductionBatch,
    ProductionBatchStatus,
    QualityRecord,
)
from app.repositories.production import PackingRepository, ProductionRepository
from app.schemas.production import (
    PackingRecordCreate,
    PackingRecordResponse,
    ProductionBatchCreate,
    ProductionBatchResponse,
    QualityCheckCreate,
    QualityRecordResponse,
)
from app.services.numbering import assign_number


class ProductionService:
    def __init__(self, db: Session):
        self.db = db
        self.prod_repo = ProductionRepository(db)
        self.packing_repo = PackingRepository(db)

    def create_production_batch(self, data: ProductionBatchCreate, supervisor_id: uuid.UUID) -> ProductionBatchResponse:
        number = assign_number(
            self.db, ProductionBatch.batch_number, "PRD", data.production_date, data.batch_number, "Production batch"
        )

        prod = self.db.get(Product, data.product_id)
        if not prod:
            raise HTTPException(status_code=404, detail="Product not found.")
        size = self.db.get(ProductSize, data.product_size_id)
        if not size or size.product_id != data.product_id:
            raise HTTPException(status_code=400, detail="Invalid product size for this product.")

        batch = ProductionBatch(
            batch_number=number,
            product_id=data.product_id,
            product_size_id=data.product_size_id,
            production_date=data.production_date,
            total_produced_quantity=data.total_produced_quantity,
            supervisor_id=supervisor_id,
            status=ProductionBatchStatus.PENDING_QC,
            remarks=data.remarks,
        )
        created = self.prod_repo.create(batch)
        return self._batch_to_dto(created)

    def record_quality_check(
        self,
        batch_id: uuid.UUID,
        data: QualityCheckCreate,
        inspector_id: uuid.UUID
    ) -> ProductionBatchResponse:
        # Locked so that simultaneous checks see each other's quantities
        batch = self.prod_repo.get_for_update(batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="Production batch not found.")

        # Accepted and rejected pieces add up over all checks. Pending and rework pieces
        # are still open, so only the figures of the newest check count.
        already_settled = sum(
            (q.accepted_quantity + q.rejected_quantity for q in batch.quality_records), Decimal("0")
        )
        sum_quantities = (
            already_settled
            + data.accepted_quantity
            + data.rejected_quantity
            + data.pending_inspection_quantity
            + data.rework_quantity
        )
        if sum_quantities > batch.total_produced_quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Quality quantities total ({sum_quantities}, including {already_settled} "
                    f"accepted or rejected in earlier checks) exceeds "
                    f"total produced quantity ({batch.total_produced_quantity})."
                )
            )

        qc = QualityRecord(
            production_batch_id=batch.id,
            inspection_date=data.inspection_date,
            inspector_id=inspector_id,
            accepted_quantity=data.accepted_quantity,
            rejected_quantity=data.rejected_quantity,
            pending_inspection_quantity=data.pending_inspection_quantity,
            rework_quantity=data.rework_quantity,
            remarks=data.remarks,
            created_at=datetime.now(timezone.utc),  # precise, as it decides which check is newest
        )
        self.db.add(qc)

        if data.pending_inspection_quantity == Decimal("0.000"):
            batch.status = ProductionBatchStatus.QC_COMPLETED

        self.db.commit()
        return self._batch_to_dto(self.prod_repo.get_with_quality(batch.id))

    def get_production_batch(self, batch_id: uuid.UUID) -> ProductionBatchResponse:
        batch = self.prod_repo.get_with_quality(batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="Production batch not found.")
        return self._batch_to_dto(batch)

    def list_production_batches(self, **kwargs) -> List[ProductionBatchResponse]:
        batches = self.prod_repo.list_batches(**kwargs)
        return [self._batch_to_dto(b) for b in batches]

    # =========================================================================
    # Packing Records
    # =========================================================================
    def create_packing_record(self, data: PackingRecordCreate, supervisor_id: uuid.UUID) -> PackingRecordResponse:
        number = assign_number(
            self.db, PackingRecord.packing_number, "PAK", data.packing_date, data.packing_number, "Packing record"
        )

        prod = self.db.get(Product, data.product_id)
        if not prod:
            raise HTTPException(status_code=404, detail="Product not found.")
        size = self.db.get(ProductSize, data.product_size_id)
        if not size or size.product_id != data.product_id:
            raise HTTPException(status_code=400, detail="Invalid product size for this product.")

        if data.production_batch_id:
            # Locked so that simultaneous packings see each other's weight
            pb = self.prod_repo.get_for_update(data.production_batch_id)
            if not pb:
                raise HTTPException(status_code=404, detail="Production batch not found.")
            if (pb.product_id, pb.product_size_id) != (data.product_id, data.product_size_id):
                raise HTTPException(
                    status_code=400,
                    detail="Production batch is for a different product or size."
                )

        # Total packed weight calculation / validation
        calculated_weight = Decimal(data.number_of_bags) * data.weight_per_bag_kg
        if data.total_packed_weight_kg is not None:
            if data.total_packed_weight_kg != calculated_weight:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Total packed weight {data.total_packed_weight_kg} does not match sum of bags ({calculated_weight} KG)."
                )
            total_weight = data.total_packed_weight_kg
        else:
            total_weight = calculated_weight

        if data.production_batch_id and size.piece_weight_grams is not None:
            self._check_packable_weight(pb, size.piece_weight_grams, total_weight)

        packing = PackingRecord(
            packing_number=number,
            product_id=data.product_id,
            product_size_id=data.product_size_id,
            production_batch_id=data.production_batch_id,
            number_of_bags=data.number_of_bags,
            weight_per_bag_kg=data.weight_per_bag_kg,
            total_packed_weight_kg=total_weight,
            packing_date=data.packing_date,
            supervisor_id=supervisor_id,
            remarks=data.remarks,
        )
        created = self.packing_repo.create(packing)
        return self._packing_to_dto(created)

    def _check_packable_weight(self, batch: ProductionBatch, piece_weight_grams: Decimal, new_weight: Decimal) -> None:
        accepted = sum((q.accepted_quantity for q in batch.quality_records), Decimal("0"))
        allowance = 1 + settings.PACKING_WEIGHT_TOLERANCE_PERCENT / 100
        limit = accepted * piece_weight_grams / 1000 * allowance
        packed = self.db.scalar(
            select(func.coalesce(func.sum(PackingRecord.total_packed_weight_kg), Decimal("0")))
            .where(PackingRecord.production_batch_id == batch.id)
        )
        if packed + new_weight > limit:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Packing {new_weight:.3f} KG is too much for this batch: {packed:.3f} KG is already packed, "
                    f"and its {accepted:.0f} accepted pieces allow at most {limit:.3f} KG."
                )
            )

    def list_packing_records(self, **kwargs) -> List[PackingRecordResponse]:
        records = self.packing_repo.list_records(**kwargs)
        return [self._packing_to_dto(r) for r in records]

    def _batch_to_dto(self, batch: ProductionBatch) -> ProductionBatchResponse:
        prod = self.db.get(Product, batch.product_id)
        size = self.db.get(ProductSize, batch.product_size_id)
        return ProductionBatchResponse(
            id=batch.id,
            batch_number=batch.batch_number,
            product_id=batch.product_id,
            product_size_id=batch.product_size_id,
            production_date=batch.production_date,
            total_produced_quantity=batch.total_produced_quantity,
            supervisor_id=batch.supervisor_id,
            status=batch.status,
            remarks=batch.remarks,
            created_at=batch.created_at,
            product_name=prod.name if prod else None,
            size_name=size.size_name if size else None,
            quality_records=[QualityRecordResponse.model_validate(q) for q in batch.quality_records],
        )

    def _packing_to_dto(self, record: PackingRecord) -> PackingRecordResponse:
        prod = self.db.get(Product, record.product_id)
        size = self.db.get(ProductSize, record.product_size_id)
        return PackingRecordResponse(
            id=record.id,
            packing_number=record.packing_number,
            product_id=record.product_id,
            product_size_id=record.product_size_id,
            production_batch_id=record.production_batch_id,
            number_of_bags=record.number_of_bags,
            weight_per_bag_kg=record.weight_per_bag_kg,
            total_packed_weight_kg=record.total_packed_weight_kg,
            packing_date=record.packing_date,
            supervisor_id=record.supervisor_id,
            remarks=record.remarks,
            created_at=record.created_at,
            product_name=prod.name if prod else None,
            size_name=size.size_name if size else None,
        )
