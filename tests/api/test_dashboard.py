"""The owner's "Aaj" page: the day's figures and what needs an answer."""
from datetime import date, timedelta
from decimal import Decimal

import pytest

A = "/api/v1"
TODAY = date(2026, 3, 10)


def days_ago(days):
    return str(TODAY - timedelta(days=days))


class Factory:
    def __init__(self, client, headers):
        self.client, self.headers = client, headers

    def call(self, method, path, body=None, status=None):
        response = self.client.request(method, A + path, headers=self.headers, json=body)
        assert response.status_code == status if status else response.status_code < 300, response.text
        return response.json()

    def add(self, path, **body):
        return self.call("POST", path, body)["id"]

    def size(self, name="Kurta", recipe=None):
        """A product with one size. Recipe: material id -> quantity for one piece."""
        product = self.call("POST", "/products", {"name": name, "initial_sizes": ["M"]})
        size = {"product_id": product["id"], "product_size_id": product["sizes"][0]["id"]}
        if recipe:
            items = [{"component_id": c, "quantity_per_piece": q} for c, q in recipe.items()]
            self.call("PUT", f"/products/{size['product_id']}/sizes/{size['product_size_id']}/recipe", {"items": items})
        return size

    def make(self, size, quantity, ago=0):
        body = {**size, "production_date": days_ago(ago), "total_produced_quantity": quantity}
        return self.add("/production-batches", **body)

    def check(self, batch, passed, failed=0):
        body = {"accepted_quantity": passed, "rejected_quantity": failed, "inspection_date": str(TODAY)}
        self.call("POST", f"/production-batches/{batch}/quality-check", body)

    def count(self, size, material, quantity, approve=True):
        body = {**size, "component_id": material, "physical_quantity": quantity, "reason": "Counted"}
        adjustment = self.add("/stock-adjustments", **body)
        if approve:
            self.call("POST", f"/stock-adjustments/{adjustment}/approve")
        return adjustment

    def work(self, size, worker, work_type, quantity, ago=0):
        entries = [{"work_type_id": work_type, "quantity": quantity}]
        body = {**size, "worker_id": worker, "work_date": days_ago(ago), "entries": entries}
        self.call("POST", "/daily-work/worker-wise", body)

    def work_type(self, name, rate):
        work_type = self.add("/work-types", name=name)
        self.add("/work-rates", work_type_id=work_type, rate=rate, effective_from="2026-01-01")
        return work_type

    def today(self, ago=0, status=None):
        return self.call("GET", f"/dashboard?day={days_ago(ago)}&today={TODAY}", status=status)

    def low(self):
        return [(m["product_name"], m["component_name"], m["pieces_left"]) for m in self.today()["low_materials"]]


@pytest.fixture
def factory(client, owner_headers):
    return Factory(client, owner_headers)


def numbers(shown, *names):
    return [Decimal(str(shown[name])) for name in names]


# --- The day ---
def test_an_empty_factory_shows_zeros(factory):
    shown = factory.today()
    assert shown.pop("day") == str(TODAY)
    assert shown.pop("low_materials") == []
    assert shown.pop("setup_unfinished") is True
    assert {Decimal(str(value)) for value in shown.values()} == {0}


def test_production_belongs_to_the_day_it_was_made(factory):
    size = factory.size()
    batch = factory.make(size, 100, ago=1)
    factory.make(size, 10, ago=1)
    factory.make(size, 40, ago=2)
    factory.check(batch, 50, 5)
    factory.check(batch, 20)
    figures = ("made", "accepted", "rejected", "to_check", "made_day_before")
    assert numbers(factory.today(ago=1), *figures) == [110, 70, 5, 35, 40]
    assert numbers(factory.today(), *figures) == [0, 0, 0, 0, 110]


def test_work_of_the_day(factory):
    size, ram, shyam = factory.size(), factory.add("/workers", name="Ram"), factory.add("/workers", name="Shyam")
    silai, press = factory.work_type("Silai", "2.50"), factory.work_type("Press", "1")
    factory.work(size, ram, silai, 10)
    factory.work(size, ram, press, 10)
    factory.work(size, shyam, silai, 4)
    factory.work(size, shyam, press, 100, ago=1)
    assert numbers(factory.today(), "work_amount", "workers_worked", "owed") == [45, 2, 145]


def test_an_advance_does_not_hide_what_others_are_owed(factory):
    size, silai = factory.size(), factory.work_type("Silai", "10")
    ram, advance = factory.add("/workers", name="Ram"), factory.add("/workers", name="Advance")
    factory.work(size, ram, silai, 13)
    for worker, amount in ((ram, 30), (advance, 40)):
        factory.add("/worker-payments", worker_id=worker, amount=amount, payment_date=str(TODAY))
    factory.call("PUT", f"/workers/{ram}", {"status": "INACTIVE"})
    assert numbers(factory.today(), "owed") == [100]


def test_waiting_corrections_are_counted(factory):
    size, cloth = factory.size(), factory.add("/components", name="Cloth")
    factory.count(size, cloth, 5)
    factory.call("POST", f"/stock-adjustments/{factory.count(size, cloth, 6, approve=False)}/reject", {})
    factory.count(size, cloth, 7, approve=False)
    assert factory.today()["corrections_waiting"] == 1


def test_setup_gaps_are_counted(factory):
    factory.size()
    factory.add("/work-types", name="Silai")
    assert numbers(factory.today(), "sizes_without_materials", "work_types_without_rate") == [1, 1]


def test_setup_is_unfinished_until_every_part_has_something(factory):
    for step in (
        lambda: factory.size(),
        lambda: factory.add("/components", name="Cloth"),
        lambda: factory.add("/workers", name="Ram"),
        lambda: factory.work_type("Silai", "2"),
    ):
        assert factory.today()["setup_unfinished"] is True
        step()
    assert factory.today()["setup_unfinished"] is False


def test_only_the_owner_sees_it(client, factory, supervisor_headers):
    assert client.get(f"{A}/dashboard?day={TODAY}&today={TODAY}", headers=supervisor_headers).status_code == 403
    factory.today(ago=-1, status=422)


# --- Material running low ---
@pytest.fixture
def cloth(factory):
    return factory.add("/components", name="Cloth")


def test_low_material_names_the_scarcest(factory, cloth):
    thread = factory.add("/components", name="Thread")
    size = factory.size(recipe={cloth: "2", thread: "0.5"})
    factory.make(size, 15, ago=2)
    factory.make(size, 5, ago=2)
    factory.make(size, 20, ago=7)
    factory.count(size, cloth, 200)
    factory.count(size, thread, "20.4")
    [low] = factory.today()["low_materials"]
    assert (low["component_name"], low["pieces_left"], Decimal(low["days_left"])) == ("Thread", 40, 2)
    assert (low["product_name"], low["size_name"]) == ("Kurta", "M")


@pytest.mark.parametrize("stock,warned", [(60, False), (59, True)])
def test_exactly_three_days_is_enough(factory, cloth, stock, warned):
    size = factory.size(recipe={cloth: "1"})
    factory.make(size, 20, ago=1)
    factory.count(size, cloth, stock)
    assert bool(factory.low()) == warned


def test_material_with_workers_counts(factory, cloth):
    size = factory.size(recipe={cloth: "1"})
    factory.make(size, 20, ago=1)
    factory.count(size, cloth, 60)
    items = [{"component_id": cloth, "quantity_issued": 30}]
    factory.add("/material-issues", **size, worker_id=factory.add("/workers", name="Ram"), issue_date=str(TODAY), items=items)
    assert factory.low() == []


def test_no_warning_without_recent_work(factory, cloth):
    factory.make(factory.size("Too old", {cloth: "1"}), 20, ago=8)
    factory.make(factory.size("Only today", {cloth: "1"}), 20)
    factory.make(factory.size("No materials"), 20, ago=1)
    for name in ("Size off", "Product off"):
        size = factory.size(name, {cloth: "1"})
        factory.make(size, 20, ago=1)
        path = f"/products/{size['product_id']}"
        factory.call("PUT", path if name == "Product off" else f"{path}/sizes/{size['product_size_id']}", {"is_active": False})
    assert factory.low() == []


def test_material_never_stocked_counts_as_none(factory, cloth):
    factory.make(factory.size(recipe={cloth: "1"}), 20, ago=1)
    assert factory.low() == [("Kurta", "Cloth", 0)]


def test_only_the_five_scarcest_are_listed(factory, cloth):
    for stock in (6, 2, 7, 1, 4, 3, 5):
        size = factory.size(f"P{stock}", {cloth: "1"})
        factory.make(size, 10, ago=1)
        factory.count(size, cloth, stock)
    assert [name for name, *_ in factory.low()] == ["P1", "P2", "P3", "P4", "P5"]
    assert factory.today()["more_low"] == 2
