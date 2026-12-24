from decimal import Decimal
from fastapi.testclient import TestClient


def setup_reporting_data(client: TestClient, owner_headers: dict, supervisor_headers: dict):
    # Product & Size
    prod = client.post(
        "/api/v1/products",
        headers=owner_headers,
        json={"code": "PROD-REP-A", "name": "Report Product", "initial_sizes": ["6", "8"]},
    ).json()
    size_6_id = next(s["id"] for s in prod["sizes"] if s["size_name"] == "6")

    # Component
    comp = client.post(
        "/api/v1/components",
        headers=owner_headers,
        json={"code": "COMP-REP", "name": "Report Component"},
    ).json()

    # Worker
    w = client.post(
        "/api/v1/workers",
        headers=owner_headers,
        json={"worker_code": "W-REP-1", "name": "Report Worker"},
    ).json()

    # Work Type & Rate
    wt = client.post(
        "/api/v1/work-types",
        headers=owner_headers,
        json={"code": "WT-REP", "name": "Report Work Type"},
    ).json()
    client.post(
        "/api/v1/work-rates",
        headers=owner_headers,
        json={"work_type_id": wt["id"], "rate": "5.00", "effective_from": "2026-01-01"},
    )

    # 1. Stock & Issue: 200 segregated, 50 issued to worker
    seg = client.post(
        "/api/v1/segregation-batches",
        headers=supervisor_headers,
        json={
            "batch_number": "SB-REP-001",
            "segregation_date": "2026-11-20",
            "items": [{"product_id": prod["id"], "product_size_id": size_6_id, "component_id": comp["id"], "quantity": "200.000"}],
        },
    ).json()
    client.post(f"/api/v1/segregation-batches/{seg['id']}/confirm", headers=supervisor_headers)

    client.post(
        "/api/v1/material-issues",
        headers=supervisor_headers,
        json={
            "issue_number": "MI-REP-001",
            "worker_id": w["id"],
            "product_id": prod["id"],
            "product_size_id": size_6_id,
            "issue_date": "2026-11-20",
            "items": [{"component_id": comp["id"], "quantity_issued": "50.000"}],
        },
    )

    # 2. Daily Work: 10 units done by worker -> 50.00 earned
    client.post(
        "/api/v1/daily-work/worker-wise",
        headers=supervisor_headers,
        json={
            "worker_id": w["id"],
            "product_id": prod["id"],
            "product_size_id": size_6_id,
            "work_date": "2026-11-20",
            "entries": [{"work_type_id": wt["id"], "quantity": "10.000"}],
        },
    )

    # 3. Production & QC: 100 produced, 95 accepted, 5 rejected
    pb = client.post(
        "/api/v1/production-batches",
        headers=supervisor_headers,
        json={
            "batch_number": "PB-REP-001",
            "product_id": prod["id"],
            "product_size_id": size_6_id,
            "production_date": "2026-11-20",
            "total_produced_quantity": "100.000",
        },
    ).json()
    client.post(
        f"/api/v1/production-batches/{pb['id']}/quality-check",
        headers=supervisor_headers,
        json={
            "inspection_date": "2026-11-20",
            "accepted_quantity": "95.000",
            "rejected_quantity": "5.000",
            "pending_inspection_quantity": "0.000",
        },
    )

    # 4. Packing: 4 bags of 20 KG -> 80 KG
    client.post(
        "/api/v1/packing-records",
        headers=supervisor_headers,
        json={
            "packing_number": "PACK-REP-001",
            "product_id": prod["id"],
            "product_size_id": size_6_id,
            "production_batch_id": pb["id"],
            "number_of_bags": 4,
            "weight_per_bag_kg": "20.000",
            "total_packed_weight_kg": "80.000",
            "packing_date": "2026-11-20",
        },
    )

    return {
        "product_id": prod["id"],
        "size_id": size_6_id,
        "worker_id": w["id"],
        "work_type_id": wt["id"],
        "component_id": comp["id"],
    }


def test_reports_endpoints(
    client: TestClient, owner_headers: dict, supervisor_headers: dict
):
    master = setup_reporting_data(client, owner_headers, supervisor_headers)

    # 1. Daily production report
    daily_res = client.get(
        f"/api/v1/reports/daily-production?product_id={master['product_id']}",
        headers=supervisor_headers,
    )
    assert daily_res.status_code == 200
    daily_data = daily_res.json()
    assert len(daily_data) == 1
    assert Decimal(str(daily_data[0]["total_produced_quantity"])) == Decimal("100.000")
    assert Decimal(str(daily_data[0]["total_accepted_quantity"])) == Decimal("95.000")
    assert Decimal(str(daily_data[0]["total_rejected_quantity"])) == Decimal("5.000")

    # 2. Monthly production report
    monthly_res = client.get(
        f"/api/v1/reports/monthly-production?product_id={master['product_id']}",
        headers=supervisor_headers,
    )
    assert monthly_res.status_code == 200
    monthly_data = monthly_res.json()
    assert len(monthly_data) == 1
    assert Decimal(str(monthly_data[0]["total_produced_quantity"])) == Decimal("100.000")

    # 3. Size-wise production report
    size_res = client.get(
        f"/api/v1/reports/size-wise-production?product_id={master['product_id']}",
        headers=supervisor_headers,
    )
    assert size_res.status_code == 200
    size_data = size_res.json()
    assert len(size_data) == 1
    assert Decimal(str(size_data[0]["total_produced_quantity"])) == Decimal("100.000")

    # 4. Worker-wise productivity report
    worker_rep_res = client.get(
        f"/api/v1/reports/worker-wise-work?worker_id={master['worker_id']}",
        headers=supervisor_headers,
    )
    assert worker_rep_res.status_code == 200
    worker_data = worker_rep_res.json()
    assert len(worker_data) == 1
    assert Decimal(str(worker_data[0]["total_quantity"])) == Decimal("10.000")
    assert Decimal(str(worker_data[0]["total_earnings"])) == Decimal("50.00")

    # 5. Operation-wise work report
    op_rep_res = client.get(
        f"/api/v1/reports/operation-wise-work?work_type_id={master['work_type_id']}",
        headers=supervisor_headers,
    )
    assert op_rep_res.status_code == 200
    op_data = op_rep_res.json()
    assert len(op_data) == 1
    assert Decimal(str(op_data[0]["total_quantity"])) == Decimal("10.000")
    assert Decimal(str(op_data[0]["total_amount"])) == Decimal("50.00")

    # 6. Inventory report (200 segregated - 50 issued = 150 available)
    inv_rep_res = client.get(
        f"/api/v1/reports/inventory?product_id={master['product_id']}",
        headers=supervisor_headers,
    )
    assert inv_rep_res.status_code == 200
    inv_data = inv_rep_res.json()
    assert len(inv_data) == 1
    assert Decimal(str(inv_data[0]["available_stock"])) == Decimal("150.000")

    # 7. Worker-held stock report (50 issued outstanding)
    wh_rep_res = client.get(
        f"/api/v1/reports/worker-held-stock?worker_id={master['worker_id']}",
        headers=supervisor_headers,
    )
    assert wh_rep_res.status_code == 200
    wh_data = wh_rep_res.json()
    assert len(wh_data) == 1
    assert Decimal(str(wh_data[0]["outstanding_quantity"])) == Decimal("50.000")

    # 8. Packing report
    pack_rep_res = client.get(
        f"/api/v1/reports/packing?product_id={master['product_id']}",
        headers=supervisor_headers,
    )
    assert pack_rep_res.status_code == 200
    pack_data = pack_rep_res.json()
    assert len(pack_data) == 1
    assert pack_data[0]["total_bags"] == 4
    assert Decimal(str(pack_data[0]["total_weight_kg"])) == Decimal("80.000")

    # 9. Worker earnings report
    earn_rep_res = client.get(
        f"/api/v1/reports/worker-earnings?worker_id={master['worker_id']}",
        headers=supervisor_headers,
    )
    assert earn_rep_res.status_code == 200
    earn_data = earn_rep_res.json()
    worker_earn = next(w for w in earn_data if w["worker_id"] == master["worker_id"])
    assert Decimal(str(worker_earn["total_earned"])) == Decimal("50.00")
    assert Decimal(str(worker_earn["total_paid"])) == Decimal("0.00")
    assert Decimal(str(worker_earn["outstanding_balance"])) == Decimal("50.00")
