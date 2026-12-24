"""Recipes, material requirements, piece weights and the packing weight check."""
from decimal import Decimal

import pytest

API = "/api/v1"


@pytest.fixture
def call(client, owner_headers):
    return lambda method, path, body=None: client.request(method, API + path, headers=owner_headers, json=body)


@pytest.fixture
def factory(call):
    product = call("POST", "/products", {"code": "P-REC", "name": "P", "initial_sizes": ["6", "8"]}).json()
    size_id = product["sizes"][0]["id"]
    return {
        "size": {"product_id": product["id"], "product_size_id": size_id},
        "url": f"/products/{product['id']}/sizes/{size_id}",
        "cap": call("POST", "/components", {"code": "CAP-R", "name": "Cap"}).json()["id"],
        "washer": call("POST", "/components", {"code": "WASH-R", "name": "Washer"}).json()["id"],
    }


def set_recipe(call, factory, cap="1", washer="2"):
    items = [
        {"component_id": factory["cap"], "quantity_per_piece": cap},
        {"component_id": factory["washer"], "quantity_per_piece": washer},
    ]
    return call("PUT", factory["url"] + "/recipe", {"items": items})


# --- Recipes ---
def test_recipe_is_saved_and_listed_by_component_name(call, factory):
    assert set_recipe(call, factory).status_code == 200
    recipe = call("GET", factory["url"] + "/recipe").json()
    assert [(i["component_name"], Decimal(i["quantity_per_piece"]), i["unit"]) for i in recipe] == [
        ("Cap", 1, "PCS"),
        ("Washer", 2, "PCS"),
    ]


def test_saving_a_recipe_replaces_the_old_one(call, factory):
    set_recipe(call, factory)
    call("PUT", factory["url"] + "/recipe", {"items": [{"component_id": factory["cap"], "quantity_per_piece": "3"}]})
    recipe = call("GET", factory["url"] + "/recipe").json()
    assert [(i["component_name"], Decimal(i["quantity_per_piece"])) for i in recipe] == [("Cap", 3)]


def test_recipe_cannot_list_a_component_twice(call, factory):
    item = {"component_id": factory["cap"], "quantity_per_piece": "1"}
    assert call("PUT", factory["url"] + "/recipe", {"items": [item, item]}).status_code == 400


def test_recipe_with_unknown_component_is_refused(call, factory):
    item = {"component_id": factory["size"]["product_id"], "quantity_per_piece": "1"}
    assert call("PUT", factory["url"] + "/recipe", {"items": [item]}).status_code == 404


def test_recipe_url_must_match_product_and_size(call, factory):
    other = call("POST", "/products", {"code": "P-X", "name": "X"}).json()["id"]
    url = f"/products/{other}/sizes/{factory['size']['product_size_id']}/recipe"
    assert call("GET", url).status_code == 404


def test_supervisor_cannot_change_a_recipe(client, supervisor_headers, factory):
    res = client.put(API + factory["url"] + "/recipe", headers=supervisor_headers, json={"items": []})
    assert res.status_code == 403


# --- Material requirement ---
def test_requirement_counts_warehouse_and_worker_stock(call, factory):
    set_recipe(call, factory)
    items = [{**factory["size"], "component_id": factory[c], "quantity": 150} for c in ("cap", "washer")]
    batch = call("POST", "/segregation-batches", {"segregation_date": "2026-12-01", "items": items}).json()
    call("POST", f"/segregation-batches/{batch['id']}/confirm")
    worker = call("POST", "/workers", {"worker_code": "W-R", "name": "Ram"}).json()["id"]
    issued = [{"component_id": factory["washer"], "quantity_issued": 50}]
    call("POST", "/material-issues", {**factory["size"], "worker_id": worker, "issue_date": "2026-12-01", "items": issued})

    result = call("GET", factory["url"] + "/material-requirement?quantity=100").json()
    assert result["can_produce"] is False
    figures = ("required", "in_warehouse", "with_workers", "shortage")
    assert {i["component_name"]: [Decimal(i[f]) for f in figures] for i in result["items"]} == {
        "Cap": [100, 150, 0, 0],
        "Washer": [200, 100, 50, 50],
    }
    assert call("GET", factory["url"] + "/material-requirement?quantity=75").json()["can_produce"] is True


def test_requirement_needs_a_recipe(call, factory):
    assert call("GET", factory["url"] + "/material-requirement?quantity=1").status_code == 400


# --- Sizes and packing weight ---
def test_size_weight_can_be_set_and_cleared(call, factory):
    assert Decimal(call("PUT", factory["url"], {"piece_weight_grams": "40.5"}).json()["piece_weight_grams"]) == Decimal("40.5")
    assert call("PUT", factory["url"], {"piece_weight_grams": None}).json()["piece_weight_grams"] is None


def test_size_cannot_be_renamed_to_an_existing_one(call, factory):
    assert call("PUT", factory["url"], {"size_name": "8"}).status_code == 400


def pack(call, factory, batch_id, bags):
    body = {**factory["size"], "production_batch_id": batch_id, "number_of_bags": bags, "weight_per_bag_kg": 10}
    return call("POST", "/packing-records", body)


@pytest.fixture
def checked_batch(call, factory):
    """1000 accepted pieces of 40 g: 40 kg, or 42 kg with the 5% allowance."""
    call("PUT", factory["url"], {"piece_weight_grams": 40})
    body = {**factory["size"], "production_date": "2026-12-01", "total_produced_quantity": 1100}
    batch_id = call("POST", "/production-batches", body).json()["id"]
    call("POST", f"/production-batches/{batch_id}/quality-check", {"accepted_quantity": 1000, "rejected_quantity": 100})
    return batch_id


def test_packing_cannot_exceed_the_accepted_weight(call, factory, checked_batch):
    res = pack(call, factory, checked_batch, 5)
    assert res.status_code == 400
    assert "accepted" in res.json()["detail"]


def test_packing_limit_counts_earlier_packing_of_the_batch(call, factory, checked_batch):
    assert pack(call, factory, checked_batch, 3).status_code == 201
    assert pack(call, factory, checked_batch, 2).status_code == 400
    assert pack(call, factory, checked_batch, 1).status_code == 201


def test_packing_is_not_limited_without_a_piece_weight(call, factory, checked_batch):
    call("PUT", factory["url"], {"piece_weight_grams": None})
    assert pack(call, factory, checked_batch, 500).status_code == 201


# --- Small gaps ---
def test_documents_without_items_are_refused(call, factory):
    assert call("POST", "/segregation-batches", {"segregation_date": "2026-12-01", "items": []}).status_code == 422


@pytest.mark.parametrize("method", ["worker-wise", "operation-wise"])
def test_work_on_a_deactivated_operation_is_refused(call, factory, method):
    worker = call("POST", "/workers", {"worker_code": "W-R", "name": "Ram"}).json()["id"]
    operation = call("POST", "/work-types", {"code": "OP-R", "name": "Fitting"}).json()["id"]
    call("POST", "/work-rates", {"work_type_id": operation, "rate": 1, "effective_from": "2026-01-01"})
    call("PUT", f"/work-types/{operation}", {"is_active": False})
    if method == "worker-wise":
        body = {"worker_id": worker, "entries": [{"work_type_id": operation, "quantity": 1}]}
    else:
        body = {"work_type_id": operation, "entries": [{"worker_id": worker, "quantity": 1}]}
    res = call("POST", f"/daily-work/{method}", {**factory["size"], "work_date": "2026-12-01", **body})
    assert res.status_code == 400
    assert "inactive" in res.json()["detail"]
