"""Automatic document numbers such as ISS-2026-0001."""
import pytest

API = "/api/v1"


@pytest.fixture
def post(client, owner_headers):
    return lambda path, body: client.post(API + path, headers=owner_headers, json=body)


@pytest.fixture
def documents(client, post):
    """Path, number field and body (without a number) for every numbered document."""
    product = post("/products", {"code": "P-NUM", "name": "P", "initial_sizes": ["6"]}).json()
    size = {"product_id": product["id"], "product_size_id": product["sizes"][0]["id"]}
    component = {"component_id": post("/components", {"code": "C-NUM", "name": "Cap"}).json()["id"]}
    worker = {"worker_id": post("/workers", {"worker_code": "W-NUM", "name": "Ram"}).json()["id"]}
    stock = post(
        "/segregation-batches",
        {"batch_number": "OPENING", "segregation_date": "2026-01-01", "items": [{**size, **component, "quantity": 100}]},
    ).json()
    post(f"/segregation-batches/{stock['id']}/confirm", None)
    issue = post(
        "/material-issues",
        {"issue_number": "OPENING", "issue_date": "2026-01-01", **size, **worker, "items": [{**component, "quantity_issued": 50}]},
    ).json()
    returned = {"material_issue_item_id": issue["items"][0]["id"], "movement_type": "RETURN", "quantity": 1}
    return {
        "PRC": ("/processing-batches", "batch_number", {**size, "raw_material_input_kg": 5, "processing_date": "2026-12-01"}),
        "SEG": ("/segregation-batches", "batch_number", {"segregation_date": "2026-12-01", "items": [{**size, **component, "quantity": 1}]}),
        "ISS": ("/material-issues", "issue_number", {**size, **worker, "issue_date": "2026-12-01", "items": [{**component, "quantity_issued": 1}]}),
        "RET": (f"/material-issues/{issue['id']}/returns", "return_number", {"return_date": "2026-12-01", "items": [returned]}),
        "ADJ": ("/stock-adjustments", "adjustment_number", {**size, **component, "physical_quantity": 5, "reason": "count"}),
        "PRD": ("/production-batches", "batch_number", {**size, "production_date": "2026-12-01", "total_produced_quantity": 10}),
        "PAK": ("/packing-records", "packing_number", {**size, "packing_date": "2026-12-01", "number_of_bags": 1, "weight_per_bag_kg": 25}),
        "PAY": ("/worker-payments", "payment_number", {**worker, "payment_date": "2026-12-01", "amount": 10}),
    }


@pytest.mark.parametrize("prefix", ["PRC", "SEG", "ISS", "RET", "ADJ", "PRD", "PAK", "PAY"])
def test_number_is_generated_when_left_out(post, documents, prefix):
    from datetime import date

    path, field, body = documents[prefix]
    year = date.today().year if prefix == "ADJ" else 2026  # adjustments carry no date of their own

    responses = [post(path, body), post(path, {**body, field: "  "})]
    assert [r.status_code for r in responses] == [201, 201]
    assert [r.json()[field] for r in responses] == [f"{prefix}-{year}-0001", f"{prefix}-{year}-0002"]


@pytest.mark.parametrize("prefix", ["PRC", "SEG", "ISS", "RET", "ADJ", "PRD", "PAK", "PAY"])
def test_own_number_is_kept_and_cannot_be_reused(post, documents, prefix):
    path, field, body = documents[prefix]
    assert post(path, {**body, field: " BOOK-7 "}).json()[field] == "BOOK-7"

    repeated = post(path, {**body, field: "BOOK-7"})
    assert repeated.status_code == 400
    assert "'BOOK-7' already exists" in repeated.json()["detail"]


def test_counting_restarts_each_year(post, documents):
    path, field, body = documents["PAY"]
    dates = ("2026-12-31", "2027-01-01", "2026-12-30")
    numbers = [post(path, {**body, "payment_date": d}).json()[field] for d in dates]
    assert numbers == ["PAY-2026-0001", "PAY-2027-0001", "PAY-2026-0002"]


def test_generated_number_skips_one_already_typed_by_hand(post, documents):
    path, field, body = documents["PAY"]
    post(path, {**body, field: "PAY-2026-0001"})
    assert post(path, body).json()[field] == "PAY-2026-0002"


def test_overlong_number_is_a_validation_error(post, documents):
    path, field, body = documents["PAY"]
    assert post(path, {**body, field: "9" * 101}).status_code == 422
