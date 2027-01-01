"""One worker's work in a month, as an Excel file."""
import uuid
from datetime import datetime
from io import BytesIO

import pytest
from openpyxl import load_workbook
from report_data import A, Factory

TOTALS = ["Product", "Size", "Type of work", "Pieces", "Unit", "Amount"]
DAYS = ["Date", "Product", "Size", "Type of work", "Pieces", "Unit", "Rate", "Amount"]


@pytest.fixture
def factory(client, owner_headers, supervisor_headers):
    return Factory(client, owner_headers, supervisor_headers)


def ask(factory, month="2026-11", worker=None, headers=None):
    return factory.client.get(
        f"{A}/workers/{worker or factory.ramesh}/monthly-work.xlsx",
        headers=headers or factory.owner,
        params={"month": month},
    )


def sheets(response):
    assert response.status_code == 200, response.text
    book = load_workbook(BytesIO(response.content))
    return {s.title: [list(r) for r in s.iter_rows(values_only=True)] for s in book}


def test_month_in_totals_and_day_by_day(factory):
    factory.work({factory.fitting: 9}, day="2026-10-31")
    factory.work({factory.fitting: 100, factory.packing: 40}, day="2026-11-01")
    factory.work({factory.fitting: 50}, day="2026-11-30")
    factory.work({factory.fitting: 9}, day="2026-12-01")
    factory.work({factory.fitting: 77}, worker=factory.worker("Amit", "W-2"))
    first, last = datetime(2026, 11, 1), datetime(2026, 11, 30)
    assert sheets(ask(factory)) == {
        "Month total": [
            ["Ramesh (W-1), 2026-11", None, None, None, None, None],
            TOTALS,
            ["Pen", "10ml", "Fitting", 150, "PCS", 300],
            ["Pen", "10ml", "Packing", 40, "PCS", 40],
            # Only money is added up: the same piece passes through several types of work
            ["Total", None, None, None, None, 340],
        ],
        "Day by day": [
            DAYS,
            [first, "Pen", "10ml", "Fitting", 100, "PCS", 2, 200],
            [first, "Pen", "10ml", "Packing", 40, "PCS", 1, 40],
            [last, "Pen", "10ml", "Fitting", 50, "PCS", 2, 100],
        ],
    }


def test_month_without_work_opens(factory):
    found = sheets(ask(factory, "2026-12"))
    assert found["Month total"][1:] == [TOTALS] and found["Day by day"] == [DAYS]


def test_rupees_only_for_people_who_may_pay(factory, test_supervisor, db):
    factory.work({factory.fitting: 100, factory.packing: 40})
    day = datetime(2026, 11, 20)
    assert sheets(ask(factory, headers=factory.supervisor)) == {
        "Month total": [
            ["Ramesh (W-1), 2026-11", None, None, None, None],
            TOTALS[:-1],
            ["Pen", "10ml", "Fitting", 100, "PCS"],
            ["Pen", "10ml", "Packing", 40, "PCS"],
        ],
        "Day by day": [
            DAYS[:-2],
            [day, "Pen", "10ml", "Fitting", 100, "PCS"],
            [day, "Pen", "10ml", "Packing", 40, "PCS"],
        ],
    }
    test_supervisor.can_pay = True
    db.commit()
    assert sheets(ask(factory, headers=factory.supervisor))["Month total"][-1][-1] == 240


def test_needs_a_login(factory):
    assert factory.client.get(f"{A}/workers/{factory.ramesh}/monthly-work.xlsx?month=2026-11").status_code == 401


def test_unknown_worker_and_bad_month(factory):
    assert ask(factory, worker=uuid.uuid4()).status_code == 404
    assert ask(factory, month="2026-13").status_code == 422
