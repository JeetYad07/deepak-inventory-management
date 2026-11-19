from fastapi.testclient import TestClient


def test_scenario_1_product_setup(client: TestClient, owner_headers: dict):
    """
    Scenario 1: Product Setup
    - Create Product A
    - Create sizes 6, 8, 10
    - Create Cap, Washer, Main Piece
    - Create workers Ram and Shyam
    - Create work types Fitting, Segregation, Goli and Bolt
    """
    # 1. Create Product A with initial sizes 6, 8, 10
    prod_payload = {
        "code": "PROD-SCENARIO-A",
        "name": "Product A",
        "description": "Scenario 1 Product A",
        "initial_sizes": ["6", "8", "10"],
    }
    prod_res = client.post("/api/v1/products", headers=owner_headers, json=prod_payload)
    assert prod_res.status_code == 201
    prod_data = prod_res.json()
    assert prod_data["code"] == "PROD-SCENARIO-A"
    assert len(prod_data["sizes"]) == 3
    size_names = [s["size_name"] for s in prod_data["sizes"]]
    assert set(size_names) == {"6", "8", "10"}
    prod_id = prod_data["id"]

    # 2. Add an additional size 12
    size_res = client.post(
        f"/api/v1/products/{prod_id}/sizes",
        headers=owner_headers,
        json={"size_name": "12", "is_active": True},
    )
    assert size_res.status_code == 201
    assert size_res.json()["size_name"] == "12"

    # Verify duplicate size is rejected
    dup_size_res = client.post(
        f"/api/v1/products/{prod_id}/sizes",
        headers=owner_headers,
        json={"size_name": "12", "is_active": True},
    )
    assert dup_size_res.status_code == 400

    # 3. Create Components: Cap, Washer, Main Piece
    components_to_create = [
        {"code": "CAP_SC1", "name": "Cap", "default_unit": "PCS"},
        {"code": "WASHER_SC1", "name": "Washer", "default_unit": "PCS"},
        {"code": "MAIN_PIECE_SC1", "name": "Main Piece", "default_unit": "PCS"},
    ]
    for comp in components_to_create:
        c_res = client.post("/api/v1/components", headers=owner_headers, json=comp)
        assert c_res.status_code == 201
        assert c_res.json()["name"] == comp["name"]

    # 4. Create workers: Ram and Shyam
    workers_to_create = [
        {"worker_code": "W_RAM", "name": "Ram", "phone": "9998887771"},
        {"worker_code": "W_SHYAM", "name": "Shyam", "phone": "9998887772"},
    ]
    for w in workers_to_create:
        w_res = client.post("/api/v1/workers", headers=owner_headers, json=w)
        assert w_res.status_code == 201
        assert w_res.json()["name"] == w["name"]

    # 5. Create work types: Fitting, Segregation, Goli and Bolt
    work_types_to_create = [
        {"code": "WT_FITTING", "name": "Fitting"},
        {"code": "WT_SEGREGATION", "name": "Segregation"},
        {"code": "WT_GOLI", "name": "Goli"},
        {"code": "WT_BOLT", "name": "Bolt"},
    ]
    for wt in work_types_to_create:
        wt_res = client.post("/api/v1/work-types", headers=owner_headers, json=wt)
        assert wt_res.status_code == 201
        assert wt_res.json()["name"] == wt["name"]


def test_supervisor_read_only_access(
    client: TestClient, owner_headers: dict, supervisor_headers: dict
):
    # Setup a product with owner
    client.post(
        "/api/v1/products",
        headers=owner_headers,
        json={"code": "PROD-READONLY", "name": "Readonly Prod"},
    )

    # Supervisor can read products
    get_res = client.get("/api/v1/products", headers=supervisor_headers)
    assert get_res.status_code == 200

    # Supervisor cannot create product (403)
    post_res = client.post(
        "/api/v1/products",
        headers=supervisor_headers,
        json={"code": "PROD-FORBIDDEN", "name": "Forbidden Prod"},
    )
    assert post_res.status_code == 403

    # Supervisor cannot create component (403)
    comp_res = client.post(
        "/api/v1/components",
        headers=supervisor_headers,
        json={"code": "COMP-FORBIDDEN", "name": "Forbidden Comp"},
    )
    assert comp_res.status_code == 403

    # Supervisor cannot create worker (403)
    worker_res = client.post(
        "/api/v1/workers",
        headers=supervisor_headers,
        json={"worker_code": "W-FORBIDDEN", "name": "Forbidden Worker"},
    )
    assert worker_res.status_code == 403

    # Supervisor cannot create work type (403)
    wt_res = client.post(
        "/api/v1/work-types",
        headers=supervisor_headers,
        json={"code": "WT-FORBIDDEN", "name": "Forbidden Work Type"},
    )
    assert wt_res.status_code == 403


def test_master_data_updates_and_unique_constraints(
    client: TestClient, owner_headers: dict
):
    # Create product
    res = client.post(
        "/api/v1/products",
        headers=owner_headers,
        json={"code": "PROD-TEST-UNIQUE", "name": "Original Name"},
    )
    assert res.status_code == 201
    prod_id = res.json()["id"]

    # Attempt duplicate code
    dup_res = client.post(
        "/api/v1/products",
        headers=owner_headers,
        json={"code": "PROD-TEST-UNIQUE", "name": "Another Name"},
    )
    assert dup_res.status_code == 400

    # Update product
    update_res = client.put(
        f"/api/v1/products/{prod_id}",
        headers=owner_headers,
        json={"name": "Updated Name", "description": "Updated Description"},
    )
    assert update_res.status_code == 200
    assert update_res.json()["name"] == "Updated Name"
    assert update_res.json()["description"] == "Updated Description"
