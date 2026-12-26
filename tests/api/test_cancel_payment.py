"""A wrong payment is cancelled, never deleted: it stays in the list and stops counting."""
from decimal import Decimal

import pytest

A = "/api/v1"


@pytest.fixture
def ram(client, owner_headers):
    return client.post(f"{A}/workers", headers=owner_headers, json={"name": "Ram"}).json()["id"]


@pytest.fixture
def pay(client, owner_headers, ram):
    def pay(amount, headers=owner_headers):
        body = {"worker_id": ram, "payment_date": "2026-03-10", "amount": amount}
        response = client.post(f"{A}/worker-payments", headers=headers, json=body)
        assert response.status_code == 201, response.text
        return response.json()

    return pay


@pytest.fixture
def cancel(client, owner_headers):
    def cancel(payment_id, reason="Typed 5000, gave 500", headers=owner_headers):
        return client.post(f"{A}/worker-payments/{payment_id}/cancel", headers=headers, json={"reason": reason})

    return cancel


def test_a_cancelled_payment_stays_in_the_list_with_who_and_why(client, owner_headers, ram, pay, cancel):
    wrong = pay("5000")
    assert (wrong["cancelled_at"], wrong["cancelled_by_name"], wrong["cancel_reason"]) == (None, None, None)

    response = cancel(wrong["id"], "  Typed 5000, gave 500 ")
    assert response.status_code == 200, response.text

    (listed,) = client.get(f"{A}/workers/{ram}/payments", headers=owner_headers).json()
    assert listed == response.json()
    assert listed["cancelled_at"] and listed["cancelled_by_name"] == wrong["paid_by_name"]
    assert listed["cancel_reason"] == "Typed 5000, gave 500"
    assert (listed["amount"], listed["payment_number"]) == (wrong["amount"], wrong["payment_number"])


def test_it_stops_counting_everywhere(client, owner_headers, ram, pay, cancel):
    wrong, right = pay("5000"), pay("500")
    assert cancel(wrong["id"]).status_code == 200

    earnings = client.get(f"{A}/workers/{ram}/earnings", headers=owner_headers).json()
    (report,) = client.get(f"{A}/reports/worker-earnings", headers=owner_headers).json()
    for figures in (earnings, report):
        assert Decimal(figures["total_paid"]) == 500
        assert Decimal(figures["outstanding_balance"]) == -500
    assert right["payment_number"] != wrong["payment_number"]


def test_the_owners_page_counts_the_money_as_owed_again(client, owner_headers, ram, pay, cancel):
    def post(path, body):
        response = client.post(f"{A}{path}", headers=owner_headers, json=body)
        assert response.status_code == 201, response.text
        return response.json()["id"] if isinstance(response.json(), dict) else None

    def owed():
        return Decimal(client.get(f"{A}/dashboard?day=2026-03-10&today=2026-03-10", headers=owner_headers).json()["owed"])

    product = post("/products", {"name": "Shirt"})
    size = post(f"/products/{product}/sizes", {"size_name": "M"})
    stitching = post("/work-types", {"name": "Stitching"})
    post("/work-rates", {"work_type_id": stitching, "rate": "5", "effective_from": "2026-01-01"})
    post("/daily-work/worker-wise", {"worker_id": ram, "work_date": "2026-03-10", "product_id": product,
                                     "product_size_id": size, "entries": [{"work_type_id": stitching, "quantity": "10"}]})
    assert owed() == 50
    wrong = pay("20")
    assert owed() == 30
    cancel(wrong["id"])
    assert owed() == 50


def test_it_can_be_cancelled_only_once(pay, cancel):
    wrong = pay("5000")
    assert cancel(wrong["id"]).status_code == 200
    again = cancel(wrong["id"], "Another reason")
    assert again.status_code == 409
    assert again.json()["detail"] == "This payment is already cancelled."


@pytest.mark.parametrize("reason", ["", "   ", "x", "x" * 201])
def test_it_needs_a_reason(pay, cancel, reason):
    assert cancel(pay("5000")["id"], reason).status_code == 422


def test_only_the_owner_can_cancel(client, owner_headers, test_supervisor, supervisor_headers, pay, cancel):
    allowed = client.put(f"{A}/auth/supervisors/{test_supervisor.id}", headers=owner_headers,
                         json={"username": "sham", "can_pay": True})
    assert allowed.status_code == 200
    own = pay("50", supervisor_headers)
    assert cancel(own["id"], headers=supervisor_headers).status_code == 403
    assert cancel(own["id"]).status_code == 200


def test_an_unknown_payment_is_not_found(cancel, ram):
    assert cancel(ram).status_code == 404
