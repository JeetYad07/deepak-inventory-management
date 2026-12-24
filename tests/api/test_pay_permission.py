"""Only the owner, and supervisors the owner allows, see wages and record payments."""
import pytest

A = "/api/v1"


@pytest.fixture
def ram(client, owner_headers):
    return client.post(f"{A}/workers", headers=owner_headers, json={"name": "Ram"}).json()["id"]


def wages(client, headers, worker):
    """Every way to see or change what workers are paid, with the status each gives."""
    payment = {"worker_id": worker, "payment_date": "2026-03-10", "amount": "50"}
    return [
        client.post(f"{A}/worker-payments", headers=headers, json=payment).status_code,
        client.get(f"{A}/workers/{worker}/payments", headers=headers).status_code,
        client.get(f"{A}/workers/{worker}/earnings", headers=headers).status_code,
        client.get(f"{A}/reports/worker-earnings", headers=headers).status_code,
        client.get(f"{A}/reports/worker-wise-work", headers=headers).status_code,
    ]


ALLOWED, REFUSED = [201, 200, 200, 200, 200], [403] * 5


def allow(client, owner_headers, supervisor, **change):
    body = {"username": "sham", **change}
    response = client.put(f"{A}/auth/supervisors/{supervisor.id}", headers=owner_headers, json=body)
    assert response.status_code == 200, response.text
    return response.json()["can_pay"]


def test_a_supervisor_may_not_pay_until_the_owner_allows_it(client, owner_headers, supervisor_headers, test_supervisor, ram):
    assert wages(client, owner_headers, ram) == ALLOWED
    assert wages(client, supervisor_headers, ram) == REFUSED
    assert allow(client, owner_headers, test_supervisor, can_pay=True) is True
    # At once, on the phone where the supervisor is already signed in
    assert wages(client, supervisor_headers, ram) == ALLOWED
    assert client.get(f"{A}/auth/me", headers=supervisor_headers).json()["can_pay"] is True
    assert allow(client, owner_headers, test_supervisor, can_pay=False) is False
    assert wages(client, supervisor_headers, ram) == REFUSED


def test_changing_only_the_login_leaves_the_permission(client, owner_headers, test_supervisor):
    allow(client, owner_headers, test_supervisor, can_pay=True)
    assert allow(client, owner_headers, test_supervisor) is True


def test_a_new_supervisor_may_pay_only_if_chosen(client, owner_headers):
    def add(name, **more):
        body = {"full_name": name, "username": name.lower(), "password": "482915", **more}
        return client.post(f"{A}/auth/supervisors", headers=owner_headers, json=body).json()["can_pay"]

    assert add("Mohan") is False
    assert add("Sohan", can_pay=True) is True


def test_a_supervisor_cannot_allow_themselves(client, supervisor_headers, test_supervisor):
    body = {"username": "sham", "can_pay": True}
    response = client.put(f"{A}/auth/supervisors/{test_supervisor.id}", headers=supervisor_headers, json=body)
    assert response.status_code == 403


def test_a_payment_names_who_recorded_it(client, owner_headers, supervisor_headers, test_supervisor, ram):
    allow(client, owner_headers, test_supervisor, can_pay=True)
    for headers in (owner_headers, supervisor_headers):
        wages(client, headers, ram)
    payments = client.get(f"{A}/workers/{ram}/payments", headers=owner_headers).json()
    assert {p["paid_by_name"] for p in payments} == {"Test Owner", "Test Supervisor"}


def test_a_supervisor_still_sees_the_amount_of_work_they_enter(client, supervisor_headers):
    assert client.get(f"{A}/daily-work", headers=supervisor_headers).status_code == 200
