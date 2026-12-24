"""Regression tests for stock, report, rate and packing data integrity."""
from decimal import Decimal

import pytest

API = "/api/v1"


@pytest.fixture
def api(client, owner_headers):
    class Api:
        def post(self, path, body=None):
            return client.post(API + path, headers=owner_headers, json=body)

        def get(self, path):
            return client.get(API + path, headers=owner_headers).json()

    return Api()


@pytest.fixture
def master(api):
    product = api.post("/products", {"code": "P-INT", "name": "P", "initial_sizes": ["6"]}).json()
    return {
        "size": {"product_id": product["id"], "product_size_id": product["sizes"][0]["id"]},
        "component_id": api.post("/components", {"code": "C-INT", "name": "Cap"}).json()["id"],
        "worker_id": api.post("/workers", {"worker_code": "W-INT", "name": "Ram"}).json()["id"],
        "work_type_id": api.post("/work-types", {"code": "WT-INT", "name": "Fitting"}).json()["id"],
    }


def add_rate(api, master, rate, effective_from):
    return api.post(
        "/work-rates",
        {"work_type_id": master["work_type_id"], "rate": rate, "effective_from": effective_from},
    )


def worker_wise(api, master, work_date, quantities=("10",)):
    return api.post(
        "/daily-work/worker-wise",
        {
            **master["size"],
            "worker_id": master["worker_id"],
            "work_date": work_date,
            "entries": [{"work_type_id": master["work_type_id"], "quantity": q} for q in quantities],
        },
    )


def make_batch(api, master, number="PB-INT", quantity="100"):
    return api.post(
        "/production-batches",
        {**master["size"], "batch_number": number, "production_date": "2026-12-01", "total_produced_quantity": quantity},
    ).json()["id"]


def quality_check(api, batch_id, accepted, pending="0", rework="0"):
    return api.post(
        f"/production-batches/{batch_id}/quality-check",
        {"accepted_quantity": accepted, "pending_inspection_quantity": pending, "rework_quantity": rework},
    )


def make_segregation(api, master, quantity="100", **item):
    return api.post(
        "/segregation-batches",
        {
            "batch_number": "SB-INT",
            "segregation_date": "2026-12-01",
            "items": [{**master["size"], "component_id": master["component_id"], "quantity": quantity, **item}],
        },
    )


def make_issue(api, master, quantity="10", **item):
    return api.post(
        "/material-issues",
        {
            **master["size"],
            "issue_number": "MI-INT",
            "worker_id": master["worker_id"],
            "issue_date": "2026-12-01",
            "items": [{"component_id": master["component_id"], "quantity_issued": quantity, **item}],
        },
    )


# --- Quality checks and production reports ---
@pytest.mark.parametrize("report", ["daily-production", "size-wise-production", "monthly-production"])
def test_reports_count_a_batch_once_when_it_has_several_quality_checks(api, master, report):
    batch_id = make_batch(api, master)
    assert quality_check(api, batch_id, "60", pending="40").status_code == 200
    assert quality_check(api, batch_id, "40").status_code == 200

    (row,) = api.get(f"/reports/{report}")
    assert row["total_batches"] == 1
    assert Decimal(row["total_produced_quantity"]) == 100
    assert Decimal(row["total_accepted_quantity"]) == 100


def test_daily_report_shows_pending_from_latest_check_only(api, master):
    batch_id = make_batch(api, master)
    quality_check(api, batch_id, "60", pending="40")
    quality_check(api, batch_id, "30", pending="10")

    (row,) = api.get("/reports/daily-production")
    assert Decimal(row["total_pending_quantity"]) == 10


def test_quality_checks_together_cannot_exceed_produced_quantity(api, master):
    batch_id = make_batch(api, master)
    quality_check(api, batch_id, "60", pending="40")

    res = quality_check(api, batch_id, "100")
    assert res.status_code == 400
    assert "exceeds total produced quantity" in res.json()["detail"]


def test_reworked_pieces_can_be_accepted_in_a_later_check(api, master):
    batch_id = make_batch(api, master)
    quality_check(api, batch_id, "80", rework="20")
    assert quality_check(api, batch_id, "20").status_code == 200


# --- Work rates ---
def test_future_rate_is_not_used_before_it_takes_effect(api, master):
    add_rate(api, master, "2.50", "2026-01-01")
    add_rate(api, master, "99", "2030-01-01")

    (entry,) = worker_wise(api, master, "2026-12-01").json()
    assert Decimal(entry["applicable_rate"]) == Decimal("2.50")


def test_backdated_work_uses_the_rate_in_effect_on_that_date(api, master):
    add_rate(api, master, "2.00", "2026-01-01")
    add_rate(api, master, "3.00", "2026-06-01")

    (entry,) = worker_wise(api, master, "2026-05-31").json()
    assert Decimal(entry["applicable_rate"]) == Decimal("2.00")


def test_work_before_any_rate_takes_effect_is_refused(api, master):
    add_rate(api, master, "2.50", "2026-06-01")

    res = worker_wise(api, master, "2026-05-31")
    assert res.status_code == 400
    assert "2026-05-31" in res.json()["detail"]


def test_fractional_paise_rate_is_kept(api, master):
    assert Decimal(add_rate(api, master, "0.125", "2026-01-01").json()["rate"]) == Decimal("0.125")

    (entry,) = worker_wise(api, master, "2026-12-01", ["1000"]).json()
    assert Decimal(entry["applicable_rate"]) == Decimal("0.125")
    assert Decimal(entry["amount"]) == Decimal("125.00")


def test_rate_too_precise_to_store_is_refused(api, master):
    assert add_rate(api, master, "0.12345", "2026-01-01").status_code == 422


# --- Daily work duplicates inside one request ---
def test_worker_wise_rejects_repeated_operation_in_one_request(api, master):
    add_rate(api, master, "2.50", "2026-01-01")
    assert worker_wise(api, master, "2026-12-01", ["10", "5"]).status_code == 400


def test_operation_wise_rejects_repeated_worker_in_one_request(api, master):
    add_rate(api, master, "2.50", "2026-01-01")
    res = api.post(
        "/daily-work/operation-wise",
        {
            **master["size"],
            "work_type_id": master["work_type_id"],
            "work_date": "2026-12-01",
            "entries": [{"worker_id": master["worker_id"], "quantity": "1"}] * 2,
        },
    )
    assert res.status_code == 400


# --- Packing ---
def test_packing_must_match_the_product_of_its_batch(api, master):
    batch_id = make_batch(api, master)
    other = api.post("/products", {"code": "P-OTHER", "name": "O", "initial_sizes": ["1"]}).json()
    res = api.post(
        "/packing-records",
        {
            "packing_number": "PK-INT",
            "product_id": other["id"],
            "product_size_id": other["sizes"][0]["id"],
            "production_batch_id": batch_id,
            "number_of_bags": 1,
            "weight_per_bag_kg": "25",
        },
    )
    assert res.status_code == 400


# --- Units ---
def test_segregation_in_a_different_unit_is_refused(api, master):
    assert make_segregation(api, master, unit="KG").status_code == 400


def test_issue_in_a_different_unit_is_refused(api, master):
    api.post(f"/segregation-batches/{make_segregation(api, master).json()['id']}/confirm")

    assert make_issue(api, master, unit="KG").status_code == 400
    (stock,) = api.get("/inventory/components")
    assert Decimal(stock["quantity"]) == 100


def test_return_in_a_different_unit_is_refused(api, master):
    api.post(f"/segregation-batches/{make_segregation(api, master).json()['id']}/confirm")
    issue = make_issue(api, master).json()
    res = api.post(
        f"/material-issues/{issue['id']}/returns",
        {
            "return_number": "MR-INT",
            "return_date": "2026-12-01",
            "items": [
                {"material_issue_item_id": issue["items"][0]["id"], "movement_type": "RETURN", "quantity": "1", "unit": "KG"}
            ],
        },
    )
    assert res.status_code == 400


def test_unit_defaults_to_the_component_unit(api, master):
    master["component_id"] = api.post(
        "/components", {"code": "C-KG", "name": "Powder", "default_unit": "KG"}
    ).json()["id"]
    batch = make_segregation(api, master).json()
    assert batch["items"][0]["unit"] == "KG"
    api.post(f"/segregation-batches/{batch['id']}/confirm")
    assert make_issue(api, master).json()["items"][0]["unit"] == "KG"


def test_adjustment_creates_stock_in_the_component_unit(api, master):
    component_id = api.post("/components", {"code": "C-KG", "name": "Powder", "default_unit": "KG"}).json()["id"]
    adjustment = api.post(
        "/stock-adjustments",
        {**master["size"], "adjustment_number": "ADJ-INT", "component_id": component_id, "physical_quantity": "5", "reason": "opening"},
    ).json()
    api.post(f"/stock-adjustments/{adjustment['id']}/approve")
    (stock,) = api.get("/inventory/components")
    assert stock["unit"] == "KG"


# --- Users ---
def test_password_longer_than_bcrypt_limit_is_a_validation_error(api):
    res = api.post("/auth/register", {"email": "long@example.com", "full_name": "L", "password": "x" * 80})
    assert res.status_code == 422
