"""Query counts, list ordering, CORS and password rules."""
from contextlib import contextmanager
from decimal import Decimal

import pytest
from sqlalchemy import event

from app.models.base import Base

API = "/api/v1"


@pytest.fixture
def post(client, owner_headers):
    def send(path, body):
        res = client.post(API + path, headers=owner_headers, json=body)
        assert res.status_code == 201, res.text
        return res.json()

    return send


@pytest.fixture
def get(client, owner_headers):
    return lambda path: client.get(API + path, headers=owner_headers).json()


@pytest.fixture
def count_queries(db):
    @contextmanager
    def counter():
        statements = []
        listener = lambda conn, cursor, statement, *rest: statements.append(statement)
        engine = db.get_bind().engine
        event.listen(engine, "before_cursor_execute", listener)
        try:
            yield statements
        finally:
            event.remove(engine, "before_cursor_execute", listener)

    return counter


@pytest.fixture
def size(post):
    product = post("/products", {"code": "P-PERF", "name": "P", "initial_sizes": ["6"]})
    return {"product_id": product["id"], "product_size_id": product["sizes"][0]["id"]}


def make_workers(post, count, prefix="W"):
    return [post("/workers", {"worker_code": f"{prefix}{i}", "name": f"{prefix}{i}"})["id"] for i in range(count)]


def make_operations(post, count, prefix="OP"):
    ids = [post("/work-types", {"code": f"{prefix}{i}", "name": f"{prefix}{i}"})["id"] for i in range(count)]
    for id in ids:
        post("/work-rates", {"work_type_id": id, "rate": "2", "effective_from": "2026-01-01"})
    return ids


def operation_wise(post, size, work_type_id, worker_ids, day="2026-12-01"):
    entries = [{"worker_id": id, "quantity": i + 1} for i, id in enumerate(worker_ids)]
    return post("/daily-work/operation-wise", {**size, "work_type_id": work_type_id, "work_date": day, "entries": entries})


def test_saving_work_for_many_workers_needs_no_extra_queries(post, size, count_queries):
    (operation,) = make_operations(post, 1)
    workers = make_workers(post, 12)
    with count_queries() as few:
        operation_wise(post, size, operation, workers[:2])
    with count_queries() as many:
        saved = operation_wise(post, size, operation, workers[2:])

    assert len(many) == len(few)
    assert [e["worker_id"] for e in saved] == workers[2:]
    assert [Decimal(e["amount"]) for e in saved] == [2 * (i + 1) for i in range(10)]


def test_saving_many_operations_needs_no_extra_queries(post, size, count_queries):
    operations = make_operations(post, 8)
    workers = make_workers(post, 2)

    def save(worker_id, work_type_ids):
        entries = [{"work_type_id": id, "quantity": "5"} for id in work_type_ids]
        return post("/daily-work/worker-wise", {**size, "worker_id": worker_id, "work_date": "2026-12-01", "entries": entries})

    with count_queries() as few:
        save(workers[0], operations[:2])
    with count_queries() as many:
        saved = save(workers[1], operations)

    assert len(many) == len(few)
    assert [e["work_type_id"] for e in saved] == operations


def test_most_specific_rate_wins_for_each_operation(post, size):
    operations = make_operations(post, 3)
    day = {"effective_from": "2026-01-01"}
    post("/work-rates", {"work_type_id": operations[1], "product_id": size["product_id"], "rate": "3", **day})
    post("/work-rates", {"work_type_id": operations[2], "product_id": size["product_id"], "rate": "3", **day})
    post("/work-rates", {"work_type_id": operations[2], **size, "rate": "4", **day})
    # A newer general rate does not override a specific one
    post("/work-rates", {"work_type_id": operations[2], "rate": "9", "effective_from": "2026-11-01"})

    saved = post(
        "/daily-work/worker-wise",
        {
            **size,
            "worker_id": make_workers(post, 1)[0],
            "work_date": "2026-12-01",
            "entries": [{"work_type_id": id, "quantity": "1"} for id in operations],
        },
    )
    assert [Decimal(e["applicable_rate"]) for e in saved] == [2, 3, 4]


def test_earnings_report_totals_and_constant_query_count(post, get, size, count_queries):
    (operation,) = make_operations(post, 1)
    ram, idle = make_workers(post, 2)
    operation_wise(post, size, operation, [ram], "2026-12-01")
    operation_wise(post, size, operation, [ram], "2026-12-02")
    for number, amount in (("PAY-1", "1.50"), ("PAY-2", "0.50")):
        post("/worker-payments", {"payment_number": number, "worker_id": ram, "payment_date": "2026-12-03", "amount": amount})

    get("/auth/me")  # so both counts start with the signed-in user loaded
    with count_queries() as few:
        rows = {r["worker_id"]: r for r in get("/reports/worker-earnings")}
    assert [Decimal(rows[ram][k]) for k in ("total_earned", "total_paid", "outstanding_balance")] == [4, 2, 2]
    assert [Decimal(rows[idle][k]) for k in ("total_earned", "total_paid", "outstanding_balance")] == [0, 0, 0]

    make_workers(post, 5, prefix="X")
    get("/auth/me")
    with count_queries() as many:
        assert len(get("/reports/worker-earnings")) == 7
    assert len(many) == len(few)


@pytest.mark.parametrize("path,code", [("products", "code"), ("components", "code"), ("workers", "worker_code"), ("work-types", "code")])
def test_master_data_lists_are_sorted_by_name(post, get, path, code):
    for name in ("Cherry", "Apple", "Banana"):
        post(f"/{path}", {code: name, "name": name})
    pages = [get(f"/{path}?skip={i}&limit=1")[0]["name"] for i in range(3)]
    assert pages == ["Apple", "Banana", "Cherry"]


def test_stock_list_is_sorted_by_name(client, owner_headers, post, get, size):
    items = [
        {**size, "component_id": post("/components", {"code": n, "name": n})["id"], "quantity": "1"}
        for n in ("Cherry", "Apple", "Banana")
    ]
    batch = post("/segregation-batches", {"batch_number": "SB", "segregation_date": "2026-12-01", "items": items})
    client.post(f"{API}/segregation-batches/{batch['id']}/confirm", headers=owner_headers)
    assert [s["component_name"] for s in get("/inventory/components")] == ["Apple", "Banana", "Cherry"]


def test_primary_keys_have_no_second_index():
    duplicates = [i.name for t in Base.metadata.tables.values() for i in t.indexes if [c.name for c in i.columns] == ["id"]]
    assert duplicates == []


def test_unknown_websites_are_not_allowed_by_cors(client):
    res = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in res.headers


def test_configured_website_is_allowed_by_cors(client):
    res = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert res.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_short_password_is_refused(client, owner_headers):
    body = {"email": "s@example.com", "full_name": "S", "password": "short12"}
    assert client.post(f"{API}/auth/register", headers=owner_headers, json=body).status_code == 422
