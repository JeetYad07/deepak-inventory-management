"""Every worker's salary for a month in one Excel file, with the same figures as the monthly slip."""
from io import BytesIO

import pytest
from openpyxl import load_workbook
from report_data import A, Factory

HEADINGS = ["Worker code", "Worker", "Phone", "Left from before", "Earned", "Paid", "Left to pay (minus is advance)"]


@pytest.fixture
def factory(client, owner_headers, supervisor_headers):
    return Factory(client, owner_headers, supervisor_headers)


def ask(factory, month, headers=None):
    return factory.client.get(
        f"{A}/reports/monthly-salary.xlsx", headers=headers or factory.owner, params={"month": month}
    )


def rows(factory, month):
    response = ask(factory, month)
    assert response.status_code == 200, response.text
    return [list(r) for r in load_workbook(BytesIO(response.content)).active.iter_rows(values_only=True)]


def pay(factory, worker, day, amount):
    return factory.post(
        "/worker-payments", {"worker_id": worker, "payment_date": day, "amount": amount}, factory.owner
    )["id"]


def test_everyone_with_the_same_figures_as_the_slip(factory):
    amit = factory.worker("Amit", "W-2")
    factory.worker("Idle", "W-3")
    factory.work({factory.fitting: 100}, day="2026-10-31")
    factory.work({factory.fitting: 50}, day="2026-11-01")
    factory.work({factory.fitting: 10}, day="2026-11-30")
    factory.work({factory.fitting: 99}, day="2026-12-01")
    pay(factory, factory.ramesh, "2026-10-31", "150")
    pay(factory, factory.ramesh, "2026-11-30", "100")
    pay(factory, amit, "2026-11-05", "500")
    found = rows(factory, "2026-11")
    assert found == [
        HEADINGS,
        ["W-2", "Amit", None, 0, 0, 500, -500],
        ["W-1", "Ramesh", None, 50, 120, 100, 70],
        [None, "Total", None, 50, 120, 600, -430],
    ]
    for worker, row in ((amit, found[1]), (factory.ramesh, found[2])):
        slip = factory.client.get(f"{A}/workers/{worker}/wage-slip?month=2026-11", headers=factory.owner).json()
        assert [float(slip[k]) for k in ("before", "earned", "paid", "balance")] == row[3:]


def test_cancelled_payment_does_not_count(factory):
    factory.work({factory.fitting: 50})
    wrong = pay(factory, factory.ramesh, "2026-11-20", "40")
    factory.post(f"/worker-payments/{wrong}/cancel", {"reason": "wrong worker"}, factory.owner)
    assert rows(factory, "2026-11")[1][3:] == [0, 100, 0, 100]


def test_a_worker_still_owed_is_listed_without_new_work(factory):
    factory.work({factory.fitting: 50})
    assert rows(factory, "2026-12")[1][3:] == [100, 0, 0, 100]


def test_empty_month_opens(factory):
    assert rows(factory, "2026-11") == [HEADINGS]


def test_only_people_who_may_pay(factory, test_supervisor, db):
    assert ask(factory, "2026-11", factory.supervisor).status_code == 403
    test_supervisor.can_pay = True
    db.commit()
    assert ask(factory, "2026-11", factory.supervisor).status_code == 200


def test_bad_month(factory):
    assert ask(factory, "2026-13").status_code == 422
