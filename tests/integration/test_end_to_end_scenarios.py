from decimal import Decimal
from fastapi.testclient import TestClient


def test_full_manufacturing_lifecycle_scenarios_1_to_12(
    client: TestClient, owner_headers: dict, supervisor_headers: dict
):
    """
    Comprehensive integration test orchestrating the full manufacturing workflow:
    1. Scenario 1: Product Setup (Product A, sizes 6, 8, 10, components, workers, operations)
    2. Rates Configuration (Fitting, Segregation, Goli, Bolt)
    3. Scenario 2: Machine processing & confirmed segregation (+500 stock)
    4. Scenario 3: Material issue to Ram (-100 stock, worker balance = 100)
    5. Scenario 4: Worker return (+10 stock, worker balance = 90)
    6. Scenario 5: Worker consumption (70) and scrap (5) (worker balance = 15, warehouse = 410)
    7. Scenario 6: Worker-wise daily work (Fitting 50, Goli 80, Bolt 40)
    8. Scenario 7: Operation-wise daily work (Fitting for Ram and Shyam)
    9. Scenario 8: Duplicate work submission rejected
    10. Scenario 9: Rate update does not alter historical earnings; payment recorded
    11. Scenario 10: Production batch (500), Quality inspection (470 accepted, 20 rejected, 10 pending), Packing (10 bags x 25kg = 250kg)
    12. Scenario 11: Stock adjustment (-5) requested by supervisor, approved by owner (stock = 405)
    13. Scenario 12: Concurrency & over-issue protection (insufficient stock rejected)
    14. Reports verification
    """
    # -------------------------------------------------------------------------
    # 1. Scenario 1: Product Setup
    # -------------------------------------------------------------------------
    prod_res = client.post(
        "/api/v1/products",
        headers=owner_headers,
        json={"code": "PROD-E2E-A", "name": "Product E2E A", "initial_sizes": ["6", "8", "10"]},
    )
    assert prod_res.status_code == 201
    prod = prod_res.json()
    prod_id = prod["id"]
    size_6_id = next(s["id"] for s in prod["sizes"] if s["size_name"] == "6")

    # Components: Cap, Washer, Main Piece
    cap = client.post("/api/v1/components", headers=owner_headers, json={"code": "CAP-E2E", "name": "Cap"}).json()
    washer = client.post("/api/v1/components", headers=owner_headers, json={"code": "WASH-E2E", "name": "Washer"}).json()
    main_p = client.post("/api/v1/components", headers=owner_headers, json={"code": "MAIN-E2E", "name": "Main Piece"}).json()

    # Workers: Ram and Shyam
    w_ram = client.post("/api/v1/workers", headers=owner_headers, json={"worker_code": "W-RAM-E2E", "name": "Ram"}).json()
    w_shyam = client.post("/api/v1/workers", headers=owner_headers, json={"worker_code": "W-SHYAM-E2E", "name": "Shyam"}).json()

    # Work Types: Fitting, Segregation, Goli, Bolt
    wt_fit = client.post("/api/v1/work-types", headers=owner_headers, json={"code": "WT-FIT-E2E", "name": "Fitting"}).json()
    wt_seg = client.post("/api/v1/work-types", headers=owner_headers, json={"code": "WT-SEG-E2E", "name": "Segregation"}).json()
    wt_goli = client.post("/api/v1/work-types", headers=owner_headers, json={"code": "WT-GOLI-E2E", "name": "Goli"}).json()
    wt_bolt = client.post("/api/v1/work-types", headers=owner_headers, json={"code": "WT-BOLT-E2E", "name": "Bolt"}).json()

    # Rates: Fitting=2.50, Segregation=1.00, Goli=1.50, Bolt=1.20
    r_fit = client.post("/api/v1/work-rates", headers=owner_headers, json={"work_type_id": wt_fit["id"], "rate": "2.50", "effective_from": "2026-01-01"}).json()
    client.post("/api/v1/work-rates", headers=owner_headers, json={"work_type_id": wt_seg["id"], "rate": "1.00", "effective_from": "2026-01-01"})
    client.post("/api/v1/work-rates", headers=owner_headers, json={"work_type_id": wt_goli["id"], "rate": "1.50", "effective_from": "2026-01-01"})
    client.post("/api/v1/work-rates", headers=owner_headers, json={"work_type_id": wt_bolt["id"], "rate": "1.20", "effective_from": "2026-01-01"})

    # -------------------------------------------------------------------------
    # 2. Scenario 2: Machine Processing & Confirmed Segregation
    # -------------------------------------------------------------------------
    pb = client.post(
        "/api/v1/processing-batches",
        headers=supervisor_headers,
        json={
            "batch_number": "PB-E2E-001",
            "product_id": prod_id,
            "product_size_id": size_6_id,
            "raw_material_input_kg": "50.000",
            "processing_date": "2026-11-20",
            "outputs": [
                {"component_id": cap["id"], "quantity": "500.000"},
                {"component_id": washer["id"], "quantity": "500.000"},
                {"component_id": main_p["id"], "quantity": "500.000"},
            ],
        },
    ).json()

    sb = client.post(
        "/api/v1/segregation-batches",
        headers=supervisor_headers,
        json={
            "batch_number": "SB-E2E-001",
            "processing_batch_id": pb["id"],
            "segregation_date": "2026-11-20",
            "items": [
                {"product_id": prod_id, "product_size_id": size_6_id, "component_id": cap["id"], "quantity": "500.000"},
                {"product_id": prod_id, "product_size_id": size_6_id, "component_id": washer["id"], "quantity": "500.000"},
                {"product_id": prod_id, "product_size_id": size_6_id, "component_id": main_p["id"], "quantity": "500.000"},
            ],
        },
    ).json()

    confirm_res = client.post(f"/api/v1/segregation-batches/{sb['id']}/confirm", headers=supervisor_headers)
    assert confirm_res.status_code == 200

    # Stock is now 500 each
    stocks = client.get(f"/api/v1/inventory/components?product_id={prod_id}", headers=supervisor_headers).json()
    cap_stock = next(s for s in stocks if s["component_id"] == cap["id"])
    assert Decimal(str(cap_stock["quantity"])) == Decimal("500.000")

    # -------------------------------------------------------------------------
    # 3. Scenario 3: Material Issue to Ram (100 each)
    # -------------------------------------------------------------------------
    issue = client.post(
        "/api/v1/material-issues",
        headers=supervisor_headers,
        json={
            "issue_number": "MI-E2E-001",
            "worker_id": w_ram["id"],
            "product_id": prod_id,
            "product_size_id": size_6_id,
            "issue_date": "2026-11-20",
            "items": [
                {"component_id": cap["id"], "quantity_issued": "100.000"},
                {"component_id": washer["id"], "quantity_issued": "100.000"},
                {"component_id": main_p["id"], "quantity_issued": "100.000"},
            ],
        },
    ).json()

    # Stock is now 400
    stocks_post_issue = client.get(f"/api/v1/inventory/components?product_id={prod_id}", headers=supervisor_headers).json()
    cap_stock_post = next(s for s in stocks_post_issue if s["component_id"] == cap["id"])
    assert Decimal(str(cap_stock_post["quantity"])) == Decimal("400.000")

    cap_item_id = next(it["id"] for it in issue["items"] if it["component_id"] == cap["id"])
    washer_item_id = next(it["id"] for it in issue["items"] if it["component_id"] == washer["id"])
    main_item_id = next(it["id"] for it in issue["items"] if it["component_id"] == main_p["id"])

    # -------------------------------------------------------------------------
    # 4. Scenario 4: Worker Return (10 each)
    # -------------------------------------------------------------------------
    client.post(
        f"/api/v1/material-issues/{issue['id']}/returns",
        headers=supervisor_headers,
        json={
            "return_number": "MR-E2E-001",
            "return_date": "2026-11-20",
            "items": [
                {"material_issue_item_id": cap_item_id, "movement_type": "RETURN", "quantity": "10.000"},
                {"material_issue_item_id": washer_item_id, "movement_type": "RETURN", "quantity": "10.000"},
                {"material_issue_item_id": main_item_id, "movement_type": "RETURN", "quantity": "10.000"},
            ],
        },
    )

    # Warehouse available stock is now 410
    stocks_post_ret = client.get(f"/api/v1/inventory/components?product_id={prod_id}", headers=supervisor_headers).json()
    cap_stock_ret = next(s for s in stocks_post_ret if s["component_id"] == cap["id"])
    assert Decimal(str(cap_stock_ret["quantity"])) == Decimal("410.000")

    # -------------------------------------------------------------------------
    # 5. Scenario 5: Consumption (70) and Scrap (5)
    # -------------------------------------------------------------------------
    client.post(
        f"/api/v1/material-issues/{issue['id']}/returns",
        headers=supervisor_headers,
        json={
            "return_number": "MR-E2E-002",
            "return_date": "2026-11-20",
            "items": [
                {"material_issue_item_id": cap_item_id, "movement_type": "CONSUMPTION", "quantity": "70.000"},
                {"material_issue_item_id": cap_item_id, "movement_type": "SCRAP", "quantity": "5.000"},
            ],
        },
    )

    # Ram's outstanding caps = 100 - 10 - 70 - 5 = 15
    ram_bal = client.get(f"/api/v1/workers/{w_ram['id']}/material-balance", headers=supervisor_headers).json()
    cap_bal = next(it for it in ram_bal["items"] if it["component_id"] == cap["id"])
    assert Decimal(str(cap_bal["outstanding"])) == Decimal("15.000")

    # Warehouse stock remains 410
    stocks_post_cons = client.get(f"/api/v1/inventory/components?product_id={prod_id}", headers=supervisor_headers).json()
    cap_stock_cons = next(s for s in stocks_post_cons if s["component_id"] == cap["id"])
    assert Decimal(str(cap_stock_cons["quantity"])) == Decimal("410.000")

    # -------------------------------------------------------------------------
    # 6. Scenario 6: Worker-wise Work Entry (Fitting: 50, Goli: 80, Bolt: 40)
    # -------------------------------------------------------------------------
    dw_res = client.post(
        "/api/v1/daily-work/worker-wise",
        headers=supervisor_headers,
        json={
            "worker_id": w_ram["id"],
            "product_id": prod_id,
            "product_size_id": size_6_id,
            "work_date": "2026-11-20",
            "entries": [
                {"work_type_id": wt_fit["id"], "quantity": "50.000"},
                {"work_type_id": wt_goli["id"], "quantity": "80.000"},
                {"work_type_id": wt_bolt["id"], "quantity": "40.000"},
            ],
        },
    )
    assert dw_res.status_code == 201
    assert len(dw_res.json()) == 3

    # -------------------------------------------------------------------------
    # 7. Scenario 7: Operation-wise Work Entry
    # -------------------------------------------------------------------------
    op_res = client.post(
        "/api/v1/daily-work/operation-wise",
        headers=supervisor_headers,
        json={
            "work_type_id": wt_fit["id"],
            "product_id": prod_id,
            "product_size_id": size_6_id,
            "work_date": "2026-11-21",
            "entries": [
                {"worker_id": w_ram["id"], "quantity": "20.000"},
                {"worker_id": w_shyam["id"], "quantity": "30.000"},
            ],
        },
    )
    assert op_res.status_code == 201
    assert len(op_res.json()) == 2

    # -------------------------------------------------------------------------
    # 8. Scenario 8: Duplicate Protection
    # -------------------------------------------------------------------------
    dup_res = client.post(
        "/api/v1/daily-work/operation-wise",
        headers=supervisor_headers,
        json={
            "work_type_id": wt_fit["id"],
            "product_id": prod_id,
            "product_size_id": size_6_id,
            "work_date": "2026-11-21",
            "entries": [{"worker_id": w_ram["id"], "quantity": "20.000"}],
        },
    )
    assert dup_res.status_code == 400

    # -------------------------------------------------------------------------
    # 9. Scenario 9: Worker Earnings & Rate Immutability
    # -------------------------------------------------------------------------
    # Ram earnings so far:
    # Day 1: 50*2.50 (125) + 80*1.50 (120) + 40*1.20 (48) = 293.00
    # Day 2: 20*2.50 (50) = 50.00
    # Total = 343.00
    earn_ram = client.get(f"/api/v1/workers/{w_ram['id']}/earnings", headers=supervisor_headers).json()
    assert Decimal(str(earn_ram["total_earnings"])) == Decimal("343.00")

    # Change fitting rate to 5.00
    client.put(f"/api/v1/work-rates/{r_fit['id']}", headers=owner_headers, json={"rate": "5.00"})

    # Historical earnings MUST NOT change
    earn_ram_post = client.get(f"/api/v1/workers/{w_ram['id']}/earnings", headers=supervisor_headers).json()
    assert Decimal(str(earn_ram_post["total_earnings"])) == Decimal("343.00")

    # Record payment of 200.00
    client.post(
        "/api/v1/worker-payments",
        headers=supervisor_headers,
        json={
            "payment_number": "PAY-E2E-001",
            "worker_id": w_ram["id"],
            "payment_date": "2026-11-21",
            "amount": "200.00",
            "payment_mode": "UPI",
        },
    )

    # Balance = 343 - 200 = 143.00
    earn_ram_paid = client.get(f"/api/v1/workers/{w_ram['id']}/earnings", headers=supervisor_headers).json()
    assert Decimal(str(earn_ram_paid["outstanding_balance"])) == Decimal("143.00")

    # -------------------------------------------------------------------------
    # 10. Scenario 10: Quality & Packing
    # -------------------------------------------------------------------------
    prod_batch = client.post(
        "/api/v1/production-batches",
        headers=supervisor_headers,
        json={
            "batch_number": "PB-FINAL-E2E",
            "product_id": prod_id,
            "product_size_id": size_6_id,
            "production_date": "2026-11-21",
            "total_produced_quantity": "500.000",
        },
    ).json()

    client.post(
        f"/api/v1/production-batches/{prod_batch['id']}/quality-check",
        headers=supervisor_headers,
        json={
            "inspection_date": "2026-11-21",
            "accepted_quantity": "470.000",
            "rejected_quantity": "20.000",
            "pending_inspection_quantity": "10.000",
        },
    )

    pack_res = client.post(
        "/api/v1/packing-records",
        headers=supervisor_headers,
        json={
            "packing_number": "PACK-E2E-001",
            "product_id": prod_id,
            "product_size_id": size_6_id,
            "production_batch_id": prod_batch["id"],
            "number_of_bags": 10,
            "weight_per_bag_kg": "25.000",
            "total_packed_weight_kg": "250.000",
            "packing_date": "2026-11-21",
        },
    )
    assert pack_res.status_code == 201
    assert Decimal(str(pack_res.json()["total_packed_weight_kg"])) == Decimal("250.000")

    # -------------------------------------------------------------------------
    # 11. Scenario 11: Stock Adjustment
    # -------------------------------------------------------------------------
    # Current stock is 410. Physical is 405 (-5 difference)
    adj = client.post(
        "/api/v1/stock-adjustments",
        headers=supervisor_headers,
        json={
            "adjustment_number": "ADJ-E2E-001",
            "product_id": prod_id,
            "product_size_id": size_6_id,
            "component_id": cap["id"],
            "physical_quantity": "405.000",
            "reason": "Damaged pieces during audit",
        },
    ).json()

    # Supervisor cannot approve
    sup_rej = client.post(f"/api/v1/stock-adjustments/{adj['id']}/approve", headers=supervisor_headers)
    assert sup_rej.status_code == 403

    # Owner approves
    own_app = client.post(f"/api/v1/stock-adjustments/{adj['id']}/approve", headers=owner_headers)
    assert own_app.status_code == 200

    # Stock is now 405
    stocks_post_adj = client.get(f"/api/v1/inventory/components?product_id={prod_id}", headers=supervisor_headers).json()
    cap_stock_adj = next(s for s in stocks_post_adj if s["component_id"] == cap["id"])
    assert Decimal(str(cap_stock_adj["quantity"])) == Decimal("405.000")

    # -------------------------------------------------------------------------
    # 12. Scenario 12: Concurrency & Negative Stock Protection
    # -------------------------------------------------------------------------
    # Attempting to issue 500 when available is 405 -> rejected
    over_issue = client.post(
        "/api/v1/material-issues",
        headers=supervisor_headers,
        json={
            "issue_number": "MI-E2E-OVER",
            "worker_id": w_ram["id"],
            "product_id": prod_id,
            "product_size_id": size_6_id,
            "issue_date": "2026-11-21",
            "items": [{"component_id": cap["id"], "quantity_issued": "500.000"}],
        },
    )
    assert over_issue.status_code == 400

    # -------------------------------------------------------------------------
    # 13. Reports Verification
    # -------------------------------------------------------------------------
    rep_inv = client.get(f"/api/v1/reports/inventory?product_id={prod_id}", headers=supervisor_headers).json()
    cap_rep = next(r for r in rep_inv if r["component_id"] == cap["id"])
    assert Decimal(str(cap_rep["available_stock"])) == Decimal("405.000")

    rep_pack = client.get(f"/api/v1/reports/packing?product_id={prod_id}", headers=supervisor_headers).json()
    assert len(rep_pack) >= 1
    assert Decimal(str(rep_pack[0]["total_weight_kg"])) == Decimal("250.000")
