"""Simultaneous-request tests. SQLite ignores row locks, so these need PostgreSQL.

Run with TEST_POSTGRES_URL=postgresql+psycopg2://user:pass@host:port/db pytest tests/postgres
Everything happens in a temporary schema, which is dropped afterwards.
"""
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.inventory import ComponentStock, MaterialIssueItem
from app.models.master_data import Component, Product, ProductSize, Worker
from app.models.production import ProductionBatch
from app.models.user import User, UserRole
from app.schemas.daily_work import WorkerPaymentCreate
from app.schemas.inventory import (
    MaterialIssueCreate,
    MaterialReturnCreate,
    SegregationBatchCreate,
    StockAdjustmentCreate,
)
from app.schemas.production import PackingRecordCreate, ProductionBatchCreate, QualityCheckCreate
from app.services.daily_work_service import DailyWorkService
from app.services.inventory_service import InventoryService
from app.services.production_service import ProductionService

URL = os.getenv("TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_POSTGRES_URL is not set")
ROUNDS = 5
DAY = date(2026, 12, 1)


@pytest.fixture(scope="module")
def sessions():
    schema = f"test_{uuid.uuid4().hex}"
    admin = create_engine(URL)
    with admin.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema}"))
    engine = create_engine(URL, connect_args={"options": f"-csearch_path={schema}"})
    try:
        Base.metadata.create_all(engine)
        yield sessionmaker(bind=engine, autoflush=False)
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        admin.dispose()


class Factory:
    """A product with its own component, worker and owner."""

    def __init__(self, sessions):
        self.sessions = sessions
        code = uuid.uuid4().hex[:8]
        with sessions() as db:
            owner = User(email=f"{code}@example.com", full_name="O", hashed_password="x", role=UserRole.OWNER)
            product = Product(code=code, name="P", sizes=[ProductSize(size_name="6")])
            component = Component(code=code, name="Cap")
            worker = Worker(worker_code=code, name="Ram")
            db.add_all([owner, product, component, worker])
            db.commit()
            self.owner_id, self.component_id, self.worker_id = owner.id, component.id, worker.id
            self.size = {"product_id": product.id, "product_size_id": product.sizes[0].id}

    def segregation(self, quantity):
        with self.sessions() as db:
            return InventoryService(db).create_segregation_batch(
                SegregationBatchCreate(
                    batch_number=uuid.uuid4().hex,
                    segregation_date=DAY,
                    items=[{**self.size, "component_id": self.component_id, "quantity": quantity}],
                ),
                self.owner_id,
            ).id

    def confirm(self, batch_id):
        with self.sessions() as db:
            InventoryService(db).confirm_segregation_batch(batch_id, self.owner_id)

    def stock(self):
        with self.sessions() as db:
            return db.scalar(select(ComponentStock.quantity).where(ComponentStock.component_id == self.component_id))


@pytest.fixture
def factory(sessions):
    return Factory(sessions)


def race(sessions, *actions):
    """Run the actions at the same moment; return 'ok' or the HTTP status of each."""
    barrier = threading.Barrier(len(actions))
    results = [None] * len(actions)

    def run(index, action):
        with sessions() as db:
            db.connection()
            barrier.wait(timeout=10)
            try:
                action(db)
                results[index] = "ok"
            except HTTPException as exc:
                results[index] = exc.status_code
            except Exception as exc:  # reported through the assertion
                results[index] = repr(exc)

    threads = [threading.Thread(target=run, args=pair) for pair in enumerate(actions)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    return sorted(results, key=str)


def test_segregation_batch_is_posted_once(sessions, factory):
    factory.confirm(factory.segregation(1))
    for _ in range(ROUNDS):
        batch_id, before = factory.segregation(10), factory.stock()
        confirm = lambda db: InventoryService(db).confirm_segregation_batch(batch_id, factory.owner_id)
        assert race(sessions, confirm, confirm) == [400, "ok"]
        assert factory.stock() - before == 10


def test_first_stock_of_a_component_from_two_batches(sessions):
    for _ in range(ROUNDS):
        factory = Factory(sessions)
        batches = [factory.segregation(10), factory.segregation(5)]
        actions = [
            lambda db, b=b: InventoryService(db).confirm_segregation_batch(b, factory.owner_id) for b in batches
        ]
        assert race(sessions, *actions) == ["ok", "ok"]
        assert factory.stock() == 15


def test_payment_is_cancelled_once(sessions, factory):
    for _ in range(ROUNDS):
        with sessions() as db:
            payment_id = DailyWorkService(db).record_payment(
                WorkerPaymentCreate(worker_id=factory.worker_id, payment_date=date(2026, 3, 1), amount=10), factory.owner_id
            ).id
        cancel = lambda db: DailyWorkService(db).cancel_payment(payment_id, "wrong", factory.owner_id)
        assert race(sessions, cancel, cancel) == [409, "ok"]


@pytest.mark.parametrize("second", ["approve", "reject"])
def test_stock_adjustment_is_actioned_once(sessions, factory, second):
    factory.confirm(factory.segregation(100))
    for _ in range(ROUNDS):
        before = factory.stock()
        with sessions() as db:
            adjustment_id = InventoryService(db).request_stock_adjustment(
                StockAdjustmentCreate(
                    **factory.size,
                    adjustment_number=uuid.uuid4().hex,
                    component_id=factory.component_id,
                    physical_quantity=before + 7,
                    reason="count",
                ),
                factory.owner_id,
            ).id

        def act(kind):
            return lambda db: getattr(InventoryService(db), f"{kind}_stock_adjustment")(
                adjustment_id, db.get(User, factory.owner_id)
            )

        assert race(sessions, act("approve"), act(second)) == [400, "ok"]
        assert factory.stock() - before in ({7} if second == "approve" else {0, 7})


def test_returns_cannot_exceed_the_issue(sessions, factory):
    factory.confirm(factory.segregation(1000))
    for _ in range(ROUNDS):
        with sessions() as db:
            issue = InventoryService(db).create_material_issue(
                MaterialIssueCreate(
                    **factory.size,
                    issue_number=uuid.uuid4().hex,
                    worker_id=factory.worker_id,
                    issue_date=DAY,
                    items=[{"component_id": factory.component_id, "quantity_issued": 10}],
                ),
                factory.owner_id,
            )
            issue_id, item_id = issue.id, issue.items[0].id
        before = factory.stock()

        def give_back(db):
            InventoryService(db).record_material_returns(
                issue_id,
                MaterialReturnCreate(
                    return_number=uuid.uuid4().hex,
                    return_date=DAY,
                    items=[{"material_issue_item_id": item_id, "movement_type": "RETURN", "quantity": 8}],
                ),
                factory.owner_id,
            )

        assert race(sessions, give_back, give_back) == [400, "ok"]
        assert factory.stock() - before == 8
        with sessions() as db:
            assert db.get(MaterialIssueItem, item_id).quantity_returned == Decimal(8)


def test_quality_checks_cannot_exceed_the_batch(sessions, factory):
    for _ in range(ROUNDS):
        with sessions() as db:
            batch_id = ProductionService(db).create_production_batch(
                ProductionBatchCreate(
                    **factory.size, batch_number=uuid.uuid4().hex, production_date=DAY, total_produced_quantity=100
                ),
                factory.owner_id,
            ).id
        check = lambda db: ProductionService(db).record_quality_check(
            batch_id, QualityCheckCreate(accepted_quantity=80), factory.owner_id
        )
        assert race(sessions, check, check) == [400, "ok"]


def make_production_batch(factory, day, quantity=1):
    return lambda db: ProductionService(db).create_production_batch(
        ProductionBatchCreate(**factory.size, production_date=day, total_produced_quantity=quantity),
        factory.owner_id,
    )


def production_numbers(sessions, year):
    with sessions() as db:
        numbers = db.scalars(
            select(ProductionBatch.batch_number).where(ProductionBatch.batch_number.like(f"PRD-{year}-%"))
        )
        return sorted(numbers)


def test_simultaneous_documents_get_different_numbers(sessions, factory):
    for year in range(2030, 2030 + ROUNDS):  # a new year each round also races the first number
        create = make_production_batch(factory, date(year, 1, 1))
        assert race(sessions, *[create] * 4) == ["ok"] * 4
        assert production_numbers(sessions, year) == [f"PRD-{year}-000{n}" for n in range(1, 5)]


def test_refused_document_does_not_use_up_a_number(sessions, factory):
    day = date(2040, 1, 1)
    with sessions() as db, pytest.raises(HTTPException):
        InventoryService(db).create_material_issue(
            MaterialIssueCreate(
                **factory.size,
                worker_id=factory.worker_id,
                issue_date=day,
                items=[{"component_id": factory.component_id, "quantity_issued": 999999}],
            ),
            factory.owner_id,
        )
    factory.confirm(factory.segregation(10))
    with sessions() as db:
        issue = InventoryService(db).create_material_issue(
            MaterialIssueCreate(
                **factory.size,
                worker_id=factory.worker_id,
                issue_date=day,
                items=[{"component_id": factory.component_id, "quantity_issued": 1}],
            ),
            factory.owner_id,
        )
        assert issue.issue_number == "ISS-2040-0001"


def test_simultaneous_packing_cannot_exceed_the_accepted_weight(sessions, factory):
    with sessions() as db:
        db.get(ProductSize, factory.size["product_size_id"]).piece_weight_grams = 100
        db.commit()
    for _ in range(ROUNDS):
        with sessions() as db:
            batch_id = make_production_batch(factory, DAY, 100)(db).id
            ProductionService(db).record_quality_check(
                batch_id, QualityCheckCreate(accepted_quantity=100), factory.owner_id
            )
        # 10 kg accepted, so only one of two 8 kg packings fits
        pack = lambda db: ProductionService(db).create_packing_record(
            PackingRecordCreate(
                **factory.size, production_batch_id=batch_id, number_of_bags=1, weight_per_bag_kg=8
            ),
            factory.owner_id,
        )
        assert race(sessions, pack, pack) == [400, "ok"]


def test_wrong_passwords_sent_together_are_all_counted(sessions):
    from app.core.security import get_password_hash
    from app.services.auth_service import AuthService

    email = f"{uuid.uuid4().hex}@example.com"
    with sessions() as db:
        db.add(User(email=email, full_name="S", hashed_password=get_password_hash("right-password"), role=UserRole.SUPERVISOR))
        db.commit()

    def guess(_):
        with sessions() as db:
            try:
                AuthService(db).login(email, "wrong")
            except HTTPException as refused:
                return refused.status_code

    with ThreadPoolExecutor(8) as pool:
        codes = sorted(pool.map(guess, range(8)))
    assert codes == [401] * 4 + [429] * 4
