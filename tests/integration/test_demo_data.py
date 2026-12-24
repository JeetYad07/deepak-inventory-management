from decimal import Decimal

import pytest

from app.core.config import settings
from app.db.demo_data import load_demo_data
from app.db.init_db import init_db


def test_demo_data_fills_every_screen(client, owner_headers, db):
    init_db(db)
    assert load_demo_data(db) is True

    get = lambda path: client.get("/api/v1" + path, headers=owner_headers).json()
    for path in (
        "/processing-batches", "/segregation-batches", "/material-issues", "/stock-adjustments", "/daily-work",
        "/production-batches", "/packing-records", "/inventory/transactions", "/reports/daily-production",
        "/reports/monthly-production", "/reports/size-wise-production", "/reports/worker-wise-work",
        "/reports/operation-wise-work", "/reports/inventory", "/reports/worker-held-stock", "/reports/packing",
    ):
        assert get(path), path
    assert any(Decimal(w["total_paid"]) > 0 for w in get("/reports/worker-earnings"))

    product = next(p for p in get("/products") if p["code"] == "DEMO-A")
    checks = [
        get(f"/products/{product['id']}/sizes/{s['id']}/material-requirement?quantity=500")["can_produce"]
        for s in product["sizes"]
    ]
    assert set(checks) == {True, False}  # shows both outcomes


def test_demo_data_is_loaded_only_once(db):
    init_db(db)
    load_demo_data(db)
    assert load_demo_data(db) is False


def test_demo_data_is_refused_in_production(db, monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "Production")
    with pytest.raises(RuntimeError, match="production"):
        load_demo_data(db)
