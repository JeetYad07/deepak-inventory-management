"""What the owner's factory setup screen relies on."""
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.models.master_data import Worker

A = "/api/v1"
PATHS = ["/workers", "/components", "/products", "/work-types"]


@pytest.fixture
def owner(client, owner_headers):
    def send(method, path, body=None, status=None):
        response = client.request(method, A + path, headers=owner_headers, json=body)
        if status:
            assert response.status_code == status, response.text
        return response

    return send


def add(owner, path, **body):
    return owner("POST", path, body, 201).json()


# --- Names, codes and units ---
@pytest.mark.parametrize("path", PATHS)
def test_blank_names_are_refused(owner, path):
    owner("POST", path, {"name": "  "}, 422)
    item = add(owner, path, name=" Good ")
    assert item["name"] == "Good"
    owner("PUT", f"{path}/{item['id']}", {"name": "  "}, 422)
    assert [row["name"] for row in owner("GET", path, status=200).json()] == ["Good"]


def test_blank_size_names_are_refused(owner):
    product = add(owner, "/products", name="Cap", initial_sizes=["M"])
    sizes = f"/products/{product['id']}/sizes"
    owner("POST", sizes, {"size_name": " "}, 422)
    owner("PUT", f"{sizes}/{product['sizes'][0]['id']}", {"size_name": " "}, 422)


def test_a_blank_name_saved_earlier_does_not_break_the_list(owner, db):
    db.add(Worker(worker_code="OLD", name=""))
    db.commit()
    assert len(owner("GET", "/workers", status=200).json()) == 1


@pytest.mark.parametrize("path,prefix", zip(PATHS, ["W", "M", "P", "K"]))
def test_codes_are_made_for_the_owner(owner, path, prefix):
    key = "worker_code" if path == "/workers" else "code"
    assert add(owner, path, name="One")[key] == f"{prefix}-001"
    assert add(owner, path, name="Two")[key] == f"{prefix}-002"
    add(owner, path, name="By hand", **{key: f"{prefix}-004"})
    assert add(owner, path, name="Next")[key] == f"{prefix}-005"


@pytest.mark.parametrize("path", PATHS[1:])
def test_names_are_unique_except_for_workers(owner, path):
    first = add(owner, path, name="Cap")
    other = add(owner, path, name="Shirt")
    for method, target in (("POST", path), ("PUT", f"{path}/{other['id']}")):
        refused = owner(method, target, {"name": " cAP "}, 400)
        assert refused.json()["detail"] == "This name is already used."
    owner("PUT", f"{path}/{first['id']}", {"name": "CAP"}, 200)


def test_two_workers_may_share_a_name(owner):
    assert add(owner, "/workers", name="Ram")["id"] != add(owner, "/workers", name="Ram")["id"]


def test_a_unit_cannot_be_changed(owner):
    path = f"/components/{add(owner, '/components', name='Cap', default_unit='PCS')['id']}"
    refused = owner("PUT", path, {"default_unit": "KG"}, 400)
    assert refused.json()["detail"] == "A material's unit cannot be changed. Switch it off and add a new one."
    assert owner("PUT", path, {"default_unit": "pcs"}, 200).json()["default_unit"] == "PCS"


def test_a_switched_off_name_can_be_used_again_but_not_twice_at_once(owner):
    old = add(owner, "/components", name="Cap")
    path = f"/components/{old['id']}"
    owner("PUT", path, {"is_active": False}, 200)
    add(owner, "/components", name="Cap", default_unit="KG")
    owner("PUT", path, {"is_active": True}, 400)


def test_repeated_sizes_are_added_once(owner):
    product = add(owner, "/products", name="Cap", initial_sizes=["M", " M ", "L", ""])
    assert sorted(size["size_name"] for size in product["sizes"]) == ["L", "M"]


# --- Rates ---
@pytest.fixture
def cap(owner):
    """A product with two sizes and one type of work."""
    product = add(owner, "/products", name="Cap", initial_sizes=["L", "M"])
    work = add(owner, "/work-types", name="Silai")
    return {
        "product": product["id"],
        "sizes": [size["id"] for size in product["sizes"]],
        "work": work["id"],
    }


TODAY = date.today()


def set_rate(owner, cap, rate, size=None, product=False, start=TODAY):
    scope = {"product_id": cap["product"] if size or product else None, "product_size_id": size}
    return add(owner, "/work-rates", work_type_id=cap["work"], rate=rate, effective_from=str(start), **scope)


def rate_used(owner, cap, size):
    body = {
        "worker_id": add(owner, "/workers", name="Ram")["id"],  # one entry per worker and day
        "product_id": cap["product"],
        "product_size_id": size,
        "work_date": str(TODAY),
        "entries": [{"work_type_id": cap["work"], "quantity": "1"}],
    }
    return Decimal(owner("POST", "/daily-work/worker-wise", body, 201).json()[0]["applicable_rate"])


def test_a_rate_needs_a_size_of_its_product(owner, cap):
    other = add(owner, "/products", name="Shirt", initial_sizes=["M"])
    for product_id in (other["id"], None):
        body = {"work_type_id": cap["work"], "product_id": product_id, "product_size_id": cap["sizes"][0], "rate": "1"}
        assert owner("POST", "/work-rates", body, 404).json()["detail"] == "Product size not found."


def test_ending_own_rates_brings_back_the_normal_rate(owner, cap):
    size = cap["sizes"][0]
    set_rate(owner, cap, "2")
    set_rate(owner, cap, "3", size=size, start=TODAY - timedelta(days=30))
    set_rate(owner, cap, "4", size=size)
    assert rate_used(owner, cap, size) == 4
    scope = {"work_type_id": cap["work"], "product_id": cap["product"], "product_size_id": size}
    assert owner("POST", "/work-rates/end-own", scope, 200).json() == {"ended": 2}
    assert rate_used(owner, cap, size) == 2
    saved = owner("GET", "/daily-work", status=200).json()
    assert sorted(Decimal(entry["applicable_rate"]) for entry in saved) == [2, 4]


def test_ending_a_products_rates_leaves_its_sizes_alone(owner, cap):
    set_rate(owner, cap, "2")
    set_rate(owner, cap, "3", product=True)
    set_rate(owner, cap, "4", size=cap["sizes"][0])
    scope = {"work_type_id": cap["work"], "product_id": cap["product"]}
    assert owner("POST", "/work-rates/end-own", scope, 200).json() == {"ended": 1}
    assert [rate_used(owner, cap, size) for size in cap["sizes"]] == [4, 2]


def test_the_normal_rate_cannot_be_ended_this_way(owner, cap):
    owner("POST", "/work-rates/end-own", {"work_type_id": cap["work"]}, 422)


def test_only_owners_end_rates(client, supervisor_headers, cap):
    scope = {"work_type_id": cap["work"], "product_id": cap["product"]}
    assert client.post(f"{A}/work-rates/end-own", headers=supervisor_headers, json=scope).status_code == 403


# --- Summary ---
def test_summary_counts_and_points_out_what_is_missing(client, owner, supervisor_headers, cap):
    path = f"/setup/summary?today={TODAY}"
    cloth = add(owner, "/components", name="Cloth")
    done, missing = cap["sizes"]
    recipe = {"items": [{"component_id": cloth["id"], "quantity_per_piece": "1"}]}
    owner("PUT", f"/products/{cap['product']}/sizes/{done}/recipe", recipe, 200)
    off = add(owner, "/products", name="Old", initial_sizes=["M"])
    owner("PUT", f"/products/{off['id']}", {"is_active": False}, 200)
    add(owner, "/work-types", name="Stopped", is_active=False)
    add(owner, "/workers", name="Ram")
    add(owner, "/workers", name="Left", status="INACTIVE")
    set_rate(owner, cap, "4", size=done)
    set_rate(owner, cap, "2", start=TODAY + timedelta(days=1))
    assert owner("GET", path, status=200).json() == {
        "workers": 1,
        "materials": 1,
        "products": 1,
        "work_types": 1,
        "sizes_without_materials": [missing],
        "work_types_without_rate": [cap["work"]],
    }
    set_rate(owner, cap, "2")
    owner("PUT", f"/products/{cap['product']}/sizes/{missing}", {"is_active": False}, 200)
    after = owner("GET", path, status=200).json()
    assert after["sizes_without_materials"] == after["work_types_without_rate"] == []
    assert client.get(A + path, headers=supervisor_headers).status_code == 403


def test_a_size_name_that_is_too_long_saves_nothing(owner):
    owner("POST", "/products", {"name": "Cap", "initial_sizes": ["S M L " * 10]}, 422)
    assert owner("GET", "/products", status=200).json() == []
