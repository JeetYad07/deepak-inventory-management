"""Made-up sample data for trying out the app. Every code starts with DEMO-."""
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.daily_work import PaymentMode, WorkRate
from app.models.inventory import MaterialMovementType as Move
from app.models.master_data import Component, Product, ProductSize, WorkType, Worker
from app.models.recipe import RecipeItem
from app.models.user import User, UserRole
from app.schemas.daily_work import WorkerPaymentCreate, WorkerWiseRequest
from app.schemas.inventory import (
    MaterialIssueCreate,
    MaterialReturnCreate,
    ProcessingBatchCreate,
    SegregationBatchCreate,
    StockAdjustmentCreate,
)
from app.schemas.production import PackingRecordCreate, ProductionBatchCreate, QualityCheckCreate
from app.services.daily_work_service import DailyWorkService
from app.services.inventory_service import InventoryService
from app.services.production_service import ProductionService

# Finished piece weight in grams, by size
PIECE_WEIGHTS = {"6": 40, "8": 55, "10": 70}
# Components in one finished piece
RECIPE = {"DEMO-CAP": 1, "DEMO-WASHER": 2, "DEMO-MAIN": 1}
COMPONENT_NAMES = {"DEMO-CAP": "Demo Cap", "DEMO-WASHER": "Demo Washer", "DEMO-MAIN": "Demo Main Piece"}
# Rupees per piece
RATES = {"Demo Fitting": "0.50", "Demo Goli": "0.25", "Demo Bolt": "0.125"}
WORKERS = ["Demo Ramesh", "Demo Suresh", "Demo Mahesh"]


def load_demo_data(db: Session) -> bool:
    """Load the sample data once. Returns False if it is already there."""
    if settings.ENVIRONMENT.strip().lower() == "production":
        raise RuntimeError("Demo data cannot be loaded in production.")
    if db.scalar(select(Product.id).where(Product.code == "DEMO-A")):
        return False
    owner_id = db.scalar(select(User.id).where(User.role == UserRole.OWNER))
    if not owner_id:
        raise RuntimeError("Create the owner account first with scripts/seed_db.py.")

    today = date.today()
    start = today - timedelta(days=10)

    # --- Master data ---
    sizes = {name: ProductSize(size_name=name, piece_weight_grams=g) for name, g in PIECE_WEIGHTS.items()}
    product = Product(code="DEMO-A", name="Demo Product A", sizes=list(sizes.values()))
    components = {code: Component(code=code, name=name) for code, name in COMPONENT_NAMES.items()}
    workers = [Worker(worker_code=f"DEMO-W{i}", name=name) for i, name in enumerate(WORKERS, 1)]
    operations = [WorkType(code=name.upper().replace(" ", "-"), name=name) for name in RATES]
    db.add_all([product, *components.values(), *workers, *operations])
    db.flush()
    for size in sizes.values():
        db.add_all(
            RecipeItem(product_size_id=size.id, component_id=components[code].id, quantity_per_piece=quantity)
            for code, quantity in RECIPE.items()
        )
    db.add_all(
        WorkRate(work_type_id=op.id, rate=Decimal(RATES[op.name]), effective_from=start) for op in operations
    )
    db.commit()

    size_keys = {
        name: {"product_id": product.id, "product_size_id": size.id} for name, size in sizes.items()
    }
    component_ids = {code: component.id for code, component in components.items()}
    worker_ids = [worker.id for worker in workers]
    operation_ids = [op.id for op in operations]

    inventory, work, production = InventoryService(db), DailyWorkService(db), ProductionService(db)

    # --- Material for each size: stock pieces, pieces issued and used by a worker ---
    # Size 10 is left short of washers so that the requirement check has something to report.
    plan = {"6": (3000, 2200, 2000), "8": (2500, 1600, 1500), "10": (1200, 1050, 1000)}
    for (name, (stocked, issued, used)), worker_id in zip(plan.items(), worker_ids):
        size = size_keys[name]
        amounts = {component_ids[code]: per_piece * stocked for code, per_piece in RECIPE.items()}
        if name == "10":
            amounts[component_ids["DEMO-WASHER"]] = 2150
        batch = inventory.create_processing_batch(
            ProcessingBatchCreate(
                **size,
                raw_material_input_kg=Decimal(stocked) * PIECE_WEIGHTS[name] / 1000 * Decimal("1.05"),
                processing_date=start,
                outputs=[{"component_id": id, "quantity": q} for id, q in amounts.items()],
            ),
            owner_id,
        )
        segregation = inventory.create_segregation_batch(
            SegregationBatchCreate(
                processing_batch_id=batch.id,
                segregation_date=start + timedelta(days=1),
                items=[{**size, "component_id": id, "quantity": q} for id, q in amounts.items()],
            ),
            owner_id,
        )
        inventory.confirm_segregation_batch(segregation.id, owner_id)

        issue = inventory.create_material_issue(
            MaterialIssueCreate(
                **size,
                worker_id=worker_id,
                issue_date=start + timedelta(days=2),
                items=[
                    {"component_id": component_ids[code], "quantity_issued": per_piece * issued}
                    for code, per_piece in RECIPE.items()
                ],
            ),
            owner_id,
        )
        per_piece = {component_ids[code]: quantity for code, quantity in RECIPE.items()}
        movements = []
        for item in issue.items:
            movements.append((item.id, Move.CONSUMPTION, per_piece[item.component_id] * used))
            movements.append((item.id, Move.SCRAP, 10))
            movements.append((item.id, Move.RETURN, 20))
        inventory.record_material_returns(
            issue.id,
            MaterialReturnCreate(
                return_date=today - timedelta(days=2),
                items=[
                    {"material_issue_item_id": id, "movement_type": move, "quantity": quantity}
                    for id, move, quantity in movements
                ],
            ),
            owner_id,
        )

    # --- Six days of work, one size per worker ---
    for day in range(3, 9):
        for index, (worker_id, size) in enumerate(zip(worker_ids, size_keys.values())):
            work.record_worker_wise(
                WorkerWiseRequest(
                    **size,
                    worker_id=worker_id,
                    work_date=start + timedelta(days=day),
                    entries=[
                        {"work_type_id": id, "quantity": 300 - 50 * index + 10 * day} for id in operation_ids
                    ],
                ),
                owner_id,
            )
    for worker_id, amount, mode in ((worker_ids[0], 1000, PaymentMode.CASH), (worker_ids[1], 750, PaymentMode.UPI)):
        work.record_payment(
            WorkerPaymentCreate(worker_id=worker_id, payment_date=today, amount=amount, payment_mode=mode), owner_id
        )

    # --- Production, quality checks as (accepted, rejected, pending), and 25 kg bags ---
    runs = {
        "6": (2000, [(1200, 50, 750), (720, 30, 0)], 3),
        "8": (1500, [(1450, 50, 0)], 3),
        "10": (1000, [], 0),
    }
    for name, (produced, checks, bags) in runs.items():
        size = size_keys[name]
        batch = production.create_production_batch(
            ProductionBatchCreate(
                **size, production_date=today - timedelta(days=2), total_produced_quantity=produced
            ),
            owner_id,
        )
        for accepted, rejected, pending in checks:
            production.record_quality_check(
                batch.id,
                QualityCheckCreate(
                    inspection_date=today - timedelta(days=1),
                    accepted_quantity=accepted,
                    rejected_quantity=rejected,
                    pending_inspection_quantity=pending,
                ),
                owner_id,
            )
        if bags:
            production.create_packing_record(
                PackingRecordCreate(
                    **size, production_batch_id=batch.id, number_of_bags=bags, weight_per_bag_kg=25, packing_date=today
                ),
                owner_id,
            )

    # --- A stock count waiting for the owner's approval ---
    inventory.request_stock_adjustment(
        StockAdjustmentCreate(
            **size_keys["6"],
            component_id=component_ids["DEMO-CAP"],
            physical_quantity=810,
            reason="Demo: 10 caps missing in the stock count",
        ),
        owner_id,
    )
    return True
