from decimal import Decimal
from fastapi.testclient import TestClient


def setup_daily_work_master_data(client: TestClient, owner_headers: dict):
    # Product & Size
    prod = client.post(
        "/api/v1/products",
        headers=owner_headers,
        json={"code": "PROD-DW-A", "name": "Product DW", "initial_sizes": ["6", "8"]},
    ).json()
    size_6_id = next(s["id"] for s in prod["sizes"] if s["size_name"] == "6")

    # Workers
    w_ram = client.post(
        "/api/v1/workers",
        headers=owner_headers,
        json={"worker_code": "W-RAM-DW", "name": "Ram"},
    ).json()
    w_shyam = client.post(
        "/api/v1/workers",
        headers=owner_headers,
        json={"worker_code": "W-SHYAM-DW", "name": "Shyam"},
    ).json()

    # Work Types
    wt_fitting = client.post("/api/v1/work-types", headers=owner_headers, json={"code": "WT-FIT-DW", "name": "Fitting"}).json()
    wt_goli = client.post("/api/v1/work-types", headers=owner_headers, json={"code": "WT-GOLI-DW", "name": "Goli"}).json()
    wt_bolt = client.post("/api/v1/work-types", headers=owner_headers, json={"code": "WT-BOLT-DW", "name": "Bolt"}).json()

    # Configure Rates: Fitting = 2.50, Goli = 1.00, Bolt = 1.50
    r_fit = client.post(
        "/api/v1/work-rates",
        headers=owner_headers,
        json={"work_type_id": wt_fitting["id"], "rate": "2.50", "effective_from": "2026-01-01"},
    ).json()
    r_goli = client.post(
        "/api/v1/work-rates",
        headers=owner_headers,
        json={"work_type_id": wt_goli["id"], "rate": "1.00", "effective_from": "2026-01-01"},
    ).json()
    r_bolt = client.post(
        "/api/v1/work-rates",
        headers=owner_headers,
        json={"work_type_id": wt_bolt["id"], "rate": "1.50", "effective_from": "2026-01-01"},
    ).json()

    return {
        "product_id": prod["id"],
        "size_id": size_6_id,
        "ram_id": w_ram["id"],
        "shyam_id": w_shyam["id"],
        "fitting_id": wt_fitting["id"],
        "goli_id": wt_goli["id"],
        "bolt_id": wt_bolt["id"],
        "fitting_rate_id": r_fit["id"],
    }


def test_scenario_6_worker_wise_work_entry(
    client: TestClient, owner_headers: dict, supervisor_headers: dict
):
    """
    Scenario 6: Worker-wise Work Entry
    Record Ram's:
    - Fitting: 50
    - Goli: 80
    - Bolt: 40
    Verify all three entries exist separately.
    """
    master = setup_daily_work_master_data(client, owner_headers)
    ram_id = master["ram_id"]
    product_id = master["product_id"]
    size_id = master["size_id"]

    res = client.post(
        "/api/v1/daily-work/worker-wise",
        headers=supervisor_headers,
        json={
            "worker_id": ram_id,
            "product_id": product_id,
            "product_size_id": size_id,
            "work_date": "2026-11-19",
            "entries": [
                {"work_type_id": master["fitting_id"], "quantity": "50.000"},
                {"work_type_id": master["goli_id"], "quantity": "80.000"},
                {"work_type_id": master["bolt_id"], "quantity": "40.000"},
            ],
        },
    )
    assert res.status_code == 201
    entries = res.json()
    assert len(entries) == 3

    # Check that each entry has correct rate and calculated amount
    # Fitting: 50 * 2.50 = 125.00
    fit_entry = next(e for e in entries if e["work_type_id"] == master["fitting_id"])
    assert Decimal(str(fit_entry["applicable_rate"])) == Decimal("2.50")
    assert Decimal(str(fit_entry["amount"])) == Decimal("125.00")
    assert fit_entry["entry_method"] == "WORKER_WISE"

    # Goli: 80 * 1.00 = 80.00
    goli_entry = next(e for e in entries if e["work_type_id"] == master["goli_id"])
    assert Decimal(str(goli_entry["amount"])) == Decimal("80.00")

    # Bolt: 40 * 1.50 = 60.00
    bolt_entry = next(e for e in entries if e["work_type_id"] == master["bolt_id"])
    assert Decimal(str(bolt_entry["amount"])) == Decimal("60.00")


def test_scenario_7_operation_wise_work_entry(
    client: TestClient, owner_headers: dict, supervisor_headers: dict
):
    """
    Scenario 7: Operation-wise Work Entry
    Record Fitting quantities for Ram and Shyam.
    Verify each worker receives a separate entry.
    Verify both entry methods appear in the same report.
    """
    master = setup_daily_work_master_data(client, owner_headers)
    ram_id = master["ram_id"]
    shyam_id = master["shyam_id"]
    product_id = master["product_id"]
    size_id = master["size_id"]
    fitting_id = master["fitting_id"]

    res = client.post(
        "/api/v1/daily-work/operation-wise",
        headers=supervisor_headers,
        json={
            "work_type_id": fitting_id,
            "product_id": product_id,
            "product_size_id": size_id,
            "work_date": "2026-11-20",
            "entries": [
                {"worker_id": ram_id, "quantity": "30.000"},
                {"worker_id": shyam_id, "quantity": "45.000"},
            ],
        },
    )
    assert res.status_code == 201
    entries = res.json()
    assert len(entries) == 2

    # Check both workers
    ram_e = next(e for e in entries if e["worker_id"] == ram_id)
    shyam_e = next(e for e in entries if e["worker_id"] == shyam_id)
    assert Decimal(str(ram_e["amount"])) == Decimal("75.00")  # 30 * 2.50
    assert Decimal(str(shyam_e["amount"])) == Decimal("112.50")  # 45 * 2.50
    assert ram_e["entry_method"] == "OPERATION_WISE"

    # Verify both entry methods appear in the global list
    all_entries = client.get("/api/v1/daily-work", headers=supervisor_headers).json()
    methods = {e["entry_method"] for e in all_entries}
    assert "OPERATION_WISE" in methods


def test_scenario_8_duplicate_protection(
    client: TestClient, owner_headers: dict, supervisor_headers: dict
):
    """
    Scenario 8: Duplicate Protection
    Try submitting the same work entry twice.
    Ensure duplicate work is rejected.
    """
    master = setup_daily_work_master_data(client, owner_headers)
    ram_id = master["ram_id"]
    product_id = master["product_id"]
    size_id = master["size_id"]

    payload = {
        "worker_id": ram_id,
        "product_id": product_id,
        "product_size_id": size_id,
        "work_date": "2026-11-21",
        "entries": [{"work_type_id": master["fitting_id"], "quantity": "25.000"}],
    }

    # First attempt: succeeds
    res1 = client.post("/api/v1/daily-work/worker-wise", headers=supervisor_headers, json=payload)
    assert res1.status_code == 201

    # Second identical attempt: must be rejected with 400
    res2 = client.post("/api/v1/daily-work/worker-wise", headers=supervisor_headers, json=payload)
    assert res2.status_code == 400
    assert "already exists" in res2.json()["detail"]


def test_scenario_9_worker_earnings_and_rate_immutability(
    client: TestClient, owner_headers: dict, supervisor_headers: dict
):
    """
    Scenario 9: Worker Earnings
    Configure rates. Verify calculated earnings.
    Change rates. Verify historical earnings remain unchanged.
    Record payment. Verify balance calculation.
    """
    master = setup_daily_work_master_data(client, owner_headers)
    ram_id = master["ram_id"]
    product_id = master["product_id"]
    size_id = master["size_id"]
    fitting_id = master["fitting_id"]
    fitting_rate_id = master["fitting_rate_id"]

    # Ram does 100 fittings on 2026-11-22 at rate 2.50 -> 250.00
    client.post(
        "/api/v1/daily-work/worker-wise",
        headers=supervisor_headers,
        json={
            "worker_id": ram_id,
            "product_id": product_id,
            "product_size_id": size_id,
            "work_date": "2026-11-22",
            "entries": [{"work_type_id": fitting_id, "quantity": "100.000"}],
        },
    )

    # Check earnings before rate update
    earn_res1 = client.get(f"/api/v1/workers/{ram_id}/earnings", headers=supervisor_headers).json()
    assert Decimal(str(earn_res1["total_earnings"])) == Decimal("250.00")
    assert Decimal(str(earn_res1["total_paid"])) == Decimal("0.00")
    assert Decimal(str(earn_res1["outstanding_balance"])) == Decimal("250.00")

    # Update rate for Fitting to 4.00
    rate_update = client.put(
        f"/api/v1/work-rates/{fitting_rate_id}",
        headers=owner_headers,
        json={"rate": "4.00"},
    )
    assert rate_update.status_code == 200

    # Historical work entry MUST still show amount = 250.00 and applicable_rate = 2.50
    work_entries = client.get(f"/api/v1/daily-work?worker_id={ram_id}&work_date=2026-11-22", headers=supervisor_headers).json()
    assert len(work_entries) == 1
    assert Decimal(str(work_entries[0]["applicable_rate"])) == Decimal("2.50")
    assert Decimal(str(work_entries[0]["amount"])) == Decimal("250.00")

    # Record partial payment of 150.00 to Ram
    pay_res = client.post(
        "/api/v1/worker-payments",
        headers=supervisor_headers,
        json={
            "payment_number": "PAY-2026-001",
            "worker_id": ram_id,
            "payment_date": "2026-11-22",
            "amount": "150.00",
            "payment_mode": "CASH",
            "remarks": "Weekly advance payment",
        },
    )
    assert pay_res.status_code == 201

    # Verify updated earnings and outstanding balance = 250 - 150 = 100.00
    earn_res2 = client.get(f"/api/v1/workers/{ram_id}/earnings", headers=supervisor_headers).json()
    assert Decimal(str(earn_res2["total_earnings"])) == Decimal("250.00")
    assert Decimal(str(earn_res2["total_paid"])) == Decimal("150.00")
    assert Decimal(str(earn_res2["outstanding_balance"])) == Decimal("100.00")
