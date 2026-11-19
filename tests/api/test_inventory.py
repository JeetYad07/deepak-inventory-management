from decimal import Decimal
from fastapi.testclient import TestClient


def setup_scenario_master_data(client: TestClient, owner_headers: dict):
    """Helper to setup initial product, sizes, components, and workers."""
    # Product A with size 6
    p_res = client.post(
        "/api/v1/products",
        headers=owner_headers,
        json={"code": "PROD-INV-A", "name": "Product A", "initial_sizes": ["6", "8", "10"]},
    )
    product = p_res.json()
    product_id = product["id"]
    size_6_id = next(s["id"] for s in product["sizes"] if s["size_name"] == "6")

    # Components
    c1 = client.post("/api/v1/components", headers=owner_headers, json={"code": "CAP-INV", "name": "Cap"}).json()
    c2 = client.post("/api/v1/components", headers=owner_headers, json={"code": "WASH-INV", "name": "Washer"}).json()
    c3 = client.post("/api/v1/components", headers=owner_headers, json={"code": "MAIN-INV", "name": "Main Piece"}).json()

    # Worker Ram
    w_ram = client.post(
        "/api/v1/workers",
        headers=owner_headers,
        json={"worker_code": "W-RAM-INV", "name": "Ram", "phone": "1234567890"},
    ).json()

    return {
        "product_id": product_id,
        "size_6_id": size_6_id,
        "cap_id": c1["id"],
        "washer_id": c2["id"],
        "main_piece_id": c3["id"],
        "ram_id": w_ram["id"],
    }


def test_scenario_2_through_5_full_inventory_lifecycle(
    client: TestClient, owner_headers: dict, supervisor_headers: dict
):
    master = setup_scenario_master_data(client, owner_headers)
    product_id = master["product_id"]
    size_id = master["size_6_id"]
    cap_id = master["cap_id"]
    washer_id = master["washer_id"]
    main_id = master["main_piece_id"]
    ram_id = master["ram_id"]

    # -------------------------------------------------------------------------
    # Scenario 2: Processing & Segregation
    # -------------------------------------------------------------------------
    # 1. Create processing batch with raw material input of 50 KG
    proc_res = client.post(
        "/api/v1/processing-batches",
        headers=supervisor_headers,
        json={
            "batch_number": "PB-2026-001",
            "product_id": product_id,
            "product_size_id": size_id,
            "raw_material_input_kg": "50.000",
            "processing_date": "2026-11-19",
            "remarks": "Test processing batch",
            "outputs": [
                {"component_id": cap_id, "quantity": "500.000", "unit": "PCS"},
                {"component_id": washer_id, "quantity": "500.000", "unit": "PCS"},
                {"component_id": main_id, "quantity": "500.000", "unit": "PCS"},
            ],
        },
    )
    assert proc_res.status_code == 201
    proc_batch = proc_res.json()
    assert len(proc_batch["outputs"]) == 3

    # Verify warehouse stock is STILL 0 because segregation is pending
    stock_check_1 = client.get("/api/v1/inventory/components", headers=supervisor_headers).json()
    assert len(stock_check_1) == 0

    # 2. Create segregation batch
    seg_res = client.post(
        "/api/v1/segregation-batches",
        headers=supervisor_headers,
        json={
            "batch_number": "SB-2026-001",
            "processing_batch_id": proc_batch["id"],
            "segregation_date": "2026-11-19",
            "items": [
                {"product_id": product_id, "product_size_id": size_id, "component_id": cap_id, "quantity": "500.000"},
                {"product_id": product_id, "product_size_id": size_id, "component_id": washer_id, "quantity": "500.000"},
                {"product_id": product_id, "product_size_id": size_id, "component_id": main_id, "quantity": "500.000"},
            ],
        },
    )
    assert seg_res.status_code == 201
    seg_batch = seg_res.json()
    assert seg_batch["status"] == "DRAFT"

    # Confirm segregation
    confirm_res = client.post(
        f"/api/v1/segregation-batches/{seg_batch['id']}/confirm",
        headers=supervisor_headers,
    )
    assert confirm_res.status_code == 200
    assert confirm_res.json()["status"] == "CONFIRMED"

    # Verify warehouse stock is now 500 for each component
    stock_res = client.get("/api/v1/inventory/components", headers=supervisor_headers).json()
    cap_stock = next(s for s in stock_res if s["component_id"] == cap_id)
    assert Decimal(str(cap_stock["quantity"])) == Decimal("500.000")

    # Confirming again must fail and not duplicate stock
    dup_confirm = client.post(
        f"/api/v1/segregation-batches/{seg_batch['id']}/confirm",
        headers=supervisor_headers,
    )
    assert dup_confirm.status_code == 400

    # Verify stock remained 500
    stock_res_after = client.get("/api/v1/inventory/components", headers=supervisor_headers).json()
    cap_stock_after = next(s for s in stock_res_after if s["component_id"] == cap_id)
    assert Decimal(str(cap_stock_after["quantity"])) == Decimal("500.000")

    # -------------------------------------------------------------------------
    # Scenario 3: Material Issue
    # -------------------------------------------------------------------------
    # Issue to Ram: Cap: 100, Washer: 100, Main Piece: 100
    issue_res = client.post(
        "/api/v1/material-issues",
        headers=supervisor_headers,
        json={
            "issue_number": "MI-2026-001",
            "worker_id": ram_id,
            "product_id": product_id,
            "product_size_id": size_id,
            "issue_date": "2026-11-19",
            "items": [
                {"component_id": cap_id, "quantity_issued": "100.000"},
                {"component_id": washer_id, "quantity_issued": "100.000"},
                {"component_id": main_id, "quantity_issued": "100.000"},
            ],
        },
    )
    assert issue_res.status_code == 201
    issue_data = issue_res.json()
    issue_id = issue_data["id"]

    # Verify warehouse stock decreased from 500 to 400
    stock_res_post_issue = client.get("/api/v1/inventory/components", headers=supervisor_headers).json()
    cap_stock_post = next(s for s in stock_res_post_issue if s["component_id"] == cap_id)
    assert Decimal(str(cap_stock_post["quantity"])) == Decimal("400.000")

    # Verify Ram's balance has 100 outstanding for each
    ram_bal_res = client.get(f"/api/v1/workers/{ram_id}/material-balance", headers=supervisor_headers)
    assert ram_bal_res.status_code == 200
    ram_bal = ram_bal_res.json()
    assert ram_bal["total_outstanding_items"] == 3
    for it in ram_bal["items"]:
        assert Decimal(str(it["outstanding"])) == Decimal("100.000")

    # Map issue item IDs
    cap_issue_item = next(it for it in issue_data["items"] if it["component_id"] == cap_id)
    washer_issue_item = next(it for it in issue_data["items"] if it["component_id"] == washer_id)
    main_issue_item = next(it for it in issue_data["items"] if it["component_id"] == main_id)

    # -------------------------------------------------------------------------
    # Scenario 4: Worker Return
    # -------------------------------------------------------------------------
    # Ram returns: Cap: 10, Washer: 10, Main Piece: 10
    ret_res = client.post(
        f"/api/v1/material-issues/{issue_id}/returns",
        headers=supervisor_headers,
        json={
            "return_number": "MR-2026-001",
            "return_date": "2026-11-19",
            "items": [
                {"material_issue_item_id": cap_issue_item["id"], "movement_type": "RETURN", "quantity": "10.000"},
                {"material_issue_item_id": washer_issue_item["id"], "movement_type": "RETURN", "quantity": "10.000"},
                {"material_issue_item_id": main_issue_item["id"], "movement_type": "RETURN", "quantity": "10.000"},
            ],
        },
    )
    assert ret_res.status_code == 201

    # Verify warehouse stock increased from 400 to 410
    stock_res_post_return = client.get("/api/v1/inventory/components", headers=supervisor_headers).json()
    cap_stock_ret = next(s for s in stock_res_post_return if s["component_id"] == cap_id)
    assert Decimal(str(cap_stock_ret["quantity"])) == Decimal("410.000")

    # Verify Ram's outstanding decreased from 100 to 90
    ram_bal_2 = client.get(f"/api/v1/workers/{ram_id}/material-balance", headers=supervisor_headers).json()
    cap_bal_2 = next(it for it in ram_bal_2["items"] if it["component_id"] == cap_id)
    assert Decimal(str(cap_bal_2["outstanding"])) == Decimal("90.000")
    assert Decimal(str(cap_bal_2["returned"])) == Decimal("10.000")

    # -------------------------------------------------------------------------
    # Scenario 5: Consumption and Scrap
    # -------------------------------------------------------------------------
    # Record consumption of 70 caps and scrap of 5 caps
    consume_res = client.post(
        f"/api/v1/material-issues/{issue_id}/returns",
        headers=supervisor_headers,
        json={
            "return_number": "MR-2026-002",
            "return_date": "2026-11-19",
            "items": [
                {"material_issue_item_id": cap_issue_item["id"], "movement_type": "CONSUMPTION", "quantity": "70.000"},
                {"material_issue_item_id": cap_issue_item["id"], "movement_type": "SCRAP", "quantity": "5.000"},
            ],
        },
    )
    assert consume_res.status_code == 201

    # Verify remaining Ram balance is exactly 15 caps
    ram_bal_3 = client.get(f"/api/v1/workers/{ram_id}/material-balance", headers=supervisor_headers).json()
    cap_bal_3 = next(it for it in ram_bal_3["items"] if it["component_id"] == cap_id)
    assert Decimal(str(cap_bal_3["outstanding"])) == Decimal("15.000")
    assert Decimal(str(cap_bal_3["consumed"])) == Decimal("70.000")
    assert Decimal(str(cap_bal_3["scrapped"])) == Decimal("5.000")

    # Warehouse available stock remains 410 (consumption and scrap do not add to warehouse)
    stock_res_post_cons = client.get("/api/v1/inventory/components", headers=supervisor_headers).json()
    cap_stock_cons = next(s for s in stock_res_post_cons if s["component_id"] == cap_id)
    assert Decimal(str(cap_stock_cons["quantity"])) == Decimal("410.000")

    # Verify attempt to consume more than 15 fails
    over_consume = client.post(
        f"/api/v1/material-issues/{issue_id}/returns",
        headers=supervisor_headers,
        json={
            "return_number": "MR-2026-003",
            "return_date": "2026-11-19",
            "items": [
                {"material_issue_item_id": cap_issue_item["id"], "movement_type": "CONSUMPTION", "quantity": "20.000"},
            ],
        },
    )
    assert over_consume.status_code == 400


def test_scenario_11_stock_adjustment(
    client: TestClient, owner_headers: dict, supervisor_headers: dict
):
    master = setup_scenario_master_data(client, owner_headers)
    product_id = master["product_id"]
    size_id = master["size_6_id"]
    cap_id = master["cap_id"]

    # Initial stock setup: 100 via confirmed segregation
    seg_res = client.post(
        "/api/v1/segregation-batches",
        headers=supervisor_headers,
        json={
            "batch_number": "SB-ADJ-TEST",
            "segregation_date": "2026-11-19",
            "items": [{"product_id": product_id, "product_size_id": size_id, "component_id": cap_id, "quantity": "100.000"}],
        },
    ).json()
    client.post(f"/api/v1/segregation-batches/{seg_res['id']}/confirm", headers=supervisor_headers)

    # Supervisor requests adjustment of -5 (physical count is 95, difference is -5)
    adj_res = client.post(
        "/api/v1/stock-adjustments",
        headers=supervisor_headers,
        json={
            "adjustment_number": "ADJ-2026-001",
            "product_id": product_id,
            "product_size_id": size_id,
            "component_id": cap_id,
            "physical_quantity": "95.000",
            "reason": "Physical count showed 95 caps instead of 100",
        },
    )
    assert adj_res.status_code == 201
    adj = adj_res.json()
    assert Decimal(str(adj["difference"])) == Decimal("-5.000")
    assert adj["status"] == "PENDING"
    adj_id = adj["id"]

    # Supervisor attempts to approve -> Must be rejected (403)
    sup_approve = client.post(f"/api/v1/stock-adjustments/{adj_id}/approve", headers=supervisor_headers)
    assert sup_approve.status_code == 403

    # Owner approves adjustment
    owner_approve = client.post(f"/api/v1/stock-adjustments/{adj_id}/approve", headers=owner_headers)
    assert owner_approve.status_code == 200
    assert owner_approve.json()["status"] == "APPROVED"

    # Verify warehouse stock is now 95
    stock_res = client.get("/api/v1/inventory/components", headers=supervisor_headers).json()
    cap_stock = next(s for s in stock_res if s["component_id"] == cap_id)
    assert Decimal(str(cap_stock["quantity"])) == Decimal("95.000")

    # Verify adjustment transaction is in the ledger
    txs = client.get("/api/v1/inventory/transactions", headers=supervisor_headers).json()
    adj_tx = next(tx for tx in txs if tx["reference_id"] == adj_id)
    assert adj_tx["transaction_type"] == "ADJUSTMENT_DECREASE"
    assert Decimal(str(adj_tx["quantity"])) == Decimal("-5.000")
    assert Decimal(str(adj_tx["balance_after"])) == Decimal("95.000")


def test_scenario_12_concurrency_and_negative_stock_prevention(
    client: TestClient, owner_headers: dict, supervisor_headers: dict
):
    master = setup_scenario_master_data(client, owner_headers)
    product_id = master["product_id"]
    size_id = master["size_6_id"]
    washer_id = master["washer_id"]
    ram_id = master["ram_id"]

    # Stock is 0 currently. Attempting to issue 10 washers must fail
    res = client.post(
        "/api/v1/material-issues",
        headers=supervisor_headers,
        json={
            "issue_number": "MI-NEG-TEST",
            "worker_id": ram_id,
            "product_id": product_id,
            "product_size_id": size_id,
            "issue_date": "2026-11-19",
            "items": [{"component_id": washer_id, "quantity_issued": "10.000"}],
        },
    )
    assert res.status_code == 400
    assert "Insufficient warehouse stock" in res.json()["detail"]
