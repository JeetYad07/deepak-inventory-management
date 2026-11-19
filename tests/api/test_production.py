from decimal import Decimal
from fastapi.testclient import TestClient


def setup_production_master_data(client: TestClient, owner_headers: dict):
    prod = client.post(
        "/api/v1/products",
        headers=owner_headers,
        json={"code": "PROD-PROD-A", "name": "Product Prod", "initial_sizes": ["6", "8"]},
    ).json()
    size_6_id = next(s["id"] for s in prod["sizes"] if s["size_name"] == "6")
    return {"product_id": prod["id"], "size_id": size_6_id}


def test_scenario_10_quality_and_packing(
    client: TestClient, owner_headers: dict, supervisor_headers: dict
):
    """
    Scenario 10: Quality and Packing
    Record 500 produced pieces.
    Accepted: 470
    Rejected: 20
    Pending: 10
    Create packing record with 10 bags of 25 KG each.
    Verify total packed weight = 250 KG.
    """
    master = setup_production_master_data(client, owner_headers)
    product_id = master["product_id"]
    size_id = master["size_id"]

    # 1. Record production batch of 500 pieces
    pb_res = client.post(
        "/api/v1/production-batches",
        headers=supervisor_headers,
        json={
            "batch_number": "PB-FINAL-001",
            "product_id": product_id,
            "product_size_id": size_id,
            "production_date": "2026-11-23",
            "total_produced_quantity": "500.000",
            "remarks": "Final assembly batch",
        },
    )
    assert pb_res.status_code == 201
    batch = pb_res.json()
    batch_id = batch["id"]
    assert Decimal(str(batch["total_produced_quantity"])) == Decimal("500.000")
    assert batch["status"] == "PENDING_QC"

    # 2. Try recording QC where sum exceeds total produced quantity (480 + 20 + 10 = 510 > 500)
    over_qc = client.post(
        f"/api/v1/production-batches/{batch_id}/quality-check",
        headers=supervisor_headers,
        json={
            "inspection_date": "2026-11-23",
            "accepted_quantity": "480.000",
            "rejected_quantity": "20.000",
            "pending_inspection_quantity": "10.000",
        },
    )
    assert over_qc.status_code == 400
    assert "exceeds total produced quantity" in over_qc.json()["detail"]

    # 3. Valid QC: Accepted: 470, Rejected: 20, Pending: 10
    qc_res = client.post(
        f"/api/v1/production-batches/{batch_id}/quality-check",
        headers=supervisor_headers,
        json={
            "inspection_date": "2026-11-23",
            "accepted_quantity": "470.000",
            "rejected_quantity": "20.000",
            "pending_inspection_quantity": "10.000",
            "remarks": "Batch QC completed",
        },
    )
    assert qc_res.status_code == 200
    qc_batch = qc_res.json()
    assert len(qc_batch["quality_records"]) == 1
    qr = qc_batch["quality_records"][0]
    assert Decimal(str(qr["accepted_quantity"])) == Decimal("470.000")
    assert Decimal(str(qr["rejected_quantity"])) == Decimal("20.000")
    assert Decimal(str(qr["pending_inspection_quantity"])) == Decimal("10.000")

    # 4. Create packing record: 10 bags of 25 KG each -> 250 KG
    pack_res = client.post(
        "/api/v1/packing-records",
        headers=supervisor_headers,
        json={
            "packing_number": "PACK-2026-001",
            "product_id": product_id,
            "product_size_id": size_id,
            "production_batch_id": batch_id,
            "number_of_bags": 10,
            "weight_per_bag_kg": "25.000",
            "total_packed_weight_kg": "250.000",
            "packing_date": "2026-11-23",
            "remarks": "Packed for distribution",
        },
    )
    assert pack_res.status_code == 201
    pack_data = pack_res.json()
    assert pack_data["number_of_bags"] == 10
    assert Decimal(str(pack_data["weight_per_bag_kg"])) == Decimal("25.000")
    assert Decimal(str(pack_data["total_packed_weight_kg"])) == Decimal("250.000")

    # 5. Verify weight mismatch rejection
    bad_pack = client.post(
        "/api/v1/packing-records",
        headers=supervisor_headers,
        json={
            "packing_number": "PACK-2026-002",
            "product_id": product_id,
            "product_size_id": size_id,
            "number_of_bags": 10,
            "weight_per_bag_kg": "25.000",
            "total_packed_weight_kg": "260.000",  # Mismatch!
        },
    )
    assert bad_pack.status_code == 400
    assert "does not match sum of bags" in bad_pack.json()["detail"]
