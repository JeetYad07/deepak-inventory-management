"""What the owner's factory setup screen relies on."""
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
