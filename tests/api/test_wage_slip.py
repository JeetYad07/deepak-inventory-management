"""One month of a worker's wages in totals: what was left before, earned, paid, and left at the end."""
import pytest

A = "/api/v1"


@pytest.fixture
def post(client, owner_headers):
    def post(path, body):
        response = client.post(f"{A}{path}", headers=owner_headers, json=body)
        assert response.status_code in (200, 201), response.text
        return response.json()

    return post


@pytest.fixture
def ram(post):
    return post("/workers", {"name": "Ram", "phone": "98765 43210"})["id"]


@pytest.fixture
def work(post, ram):
    product = post("/products", {"name": "Shirt"})["id"]
    size = post(f"/products/{product}/sizes", {"size_name": "M"})["id"]
    stitching = post("/work-types", {"name": "Stitching"})["id"]
    post("/work-rates", {"work_type_id": stitching, "rate": "5", "effective_from": "2026-01-01"})
    return lambda day, pieces: post("/daily-work/worker-wise", {
        "worker_id": ram, "work_date": day, "product_id": product, "product_size_id": size,
        "entries": [{"work_type_id": stitching, "quantity": str(pieces)}]})


@pytest.fixture
def pay(post, ram):
    return lambda day, amount: post("/worker-payments", {"worker_id": ram, "payment_date": day, "amount": amount})


@pytest.fixture
def slip(client, owner_headers, ram):
    def slip(month, headers=owner_headers, worker=ram):
        return client.get(f"{A}/workers/{worker}/wage-slip?month={month}", headers=headers)

    return slip


def figures(response):
    assert response.status_code == 200, response.text
    return [float(response.json()[k]) for k in ("before", "earned", "paid", "balance")]


def test_each_month_starts_with_what_the_last_one_left(work, pay, slip):
    work("2026-01-31", 100)
    pay("2026-01-31", "300")
    work("2026-02-01", 40)
    work("2026-02-28", 20)
    pay("2026-02-28", "450")
    work("2026-03-01", 10)
    assert figures(slip("2026-01")) == [0, 500, 300, 200]
    assert figures(slip("2026-02")) == [200, 300, 450, 50]
    assert figures(slip("2026-03")) == [50, 50, 0, 100]
    assert figures(slip("2026-04")) == [100, 0, 0, 100]


def test_december_ends_with_the_year(work, slip):
    work("2026-12-31", 10)
    work("2027-01-01", 20)
    assert figures(slip("2026-12")) == [0, 50, 0, 50]
    assert figures(slip("2027-01")) == [50, 100, 0, 150]


def test_a_cancelled_payment_is_left_out(post, pay, slip):
    for day in ("2026-01-10", "2026-02-10"):
        wrong = pay(day, "5000")
        post(f"/worker-payments/{wrong['id']}/cancel", {"reason": "typed wrong"})
    pay("2026-02-10", "500")
    assert figures(slip("2026-02")) == [0, 0, 500, -500]


def test_it_names_the_worker_and_the_phone(slip):
    body = slip("2026-02").json()
    assert (body["worker_name"], body["phone"], body["month"]) == ("Ram", "98765 43210", "2026-02")


def test_the_last_slip_agrees_with_the_wages_page(client, owner_headers, work, pay, slip, ram):
    work("2026-01-10", 33)
    pay("2026-02-10", "12.50")
    page = client.get(f"{A}/workers/{ram}/earnings", headers=owner_headers).json()
    assert float(slip("2026-02").json()["balance"]) == float(page["outstanding_balance"])


@pytest.mark.parametrize("month", ["", "2026", "2026-13", "2026-00", "2026-1", "0000-01", "2026-01-01"])
def test_the_month_must_be_real(slip, month):
    assert slip(month).status_code == 422


def test_only_people_who_pay_see_it(client, owner_headers, test_supervisor, supervisor_headers, slip):
    assert slip("2026-02", supervisor_headers).status_code == 403
    client.put(f"{A}/auth/supervisors/{test_supervisor.id}", headers=owner_headers, json={"username": "sham", "can_pay": True})
    assert slip("2026-02", supervisor_headers).status_code == 200


def test_an_unknown_worker_is_not_found(slip, test_owner):
    assert slip("2026-02", worker=test_owner.id).status_code == 404
