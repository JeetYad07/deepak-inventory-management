from decimal import Decimal

import pytest
from report_data import A, DAY, Factory


@pytest.fixture
def factory(client, owner_headers, supervisor_headers):
    return Factory(client, owner_headers, supervisor_headers)


def report(factory, day=DAY, headers=None):
    response = factory.client.get(f"{A}/reports/daily-workers", headers=headers or factory.owner, params={"day": day})
    assert response.status_code == 200, response.text
    return response.json()


def lines(rows, name):
    return [(r[name], Decimal(r["quantity"]), r["unit"]) for r in rows]


def test_day_shows_given_work_and_moved(factory):
    first = factory.give(factory.body, 300)
    factory.give(factory.body, 200)
    factory.work({factory.fitting: 450, factory.packing: 200})
    factory.move(first, RETURN=20, SCRAP=5)

    [ramesh] = report(factory)
    assert (ramesh["worker_code"], ramesh["worker_name"]) == ("W-1", "Ramesh")
    assert lines(ramesh["given"], "component_name") == [("Body", 500, "PCS")]
    assert (ramesh["given"][0]["product_name"], ramesh["given"][0]["size_name"]) == ("Pen", "10ml")
    assert lines(ramesh["work"], "work_type_name") == [("Fitting", 450, "PCS"), ("Packing", 200, "PCS")]
    assert {m["movement_type"]: Decimal(m["quantity"]) for m in ramesh["moved"]} == {"RETURN": 20, "SCRAP": 5}
    assert lines(ramesh["held_now"], "component_name") == [("Body", 475, "PCS")]
    assert set(ramesh) == {
        "worker_id", "worker_code", "worker_name", "given", "moved", "work", "held_now", "work_amount",
    }


def test_units_stay_apart(factory):
    factory.give(factory.body, 10)
    factory.give(factory.ink, 2)
    assert lines(report(factory)[0]["given"], "component_name") == [("Body", 10, "PCS"), ("Ink", 2, "KG")]


def test_only_that_day(factory):
    factory.give(factory.body, 100, day="2026-11-19")
    factory.work({factory.fitting: 50}, day="2026-11-19")
    assert report(factory) == []
    assert len(report(factory, "2026-11-19")) == 1


def test_return_alone_lists_the_worker(factory):
    issue = factory.give(factory.body, 100, day="2026-11-19")
    factory.move(issue, RETURN=30)
    [ramesh] = report(factory)
    assert ramesh["given"] == []
    assert lines(ramesh["moved"], "component_name") == [("Body", 30, "PCS")]


def test_same_names_stay_apart(factory):
    other = factory.worker("Ramesh", "W-2")
    factory.work({factory.fitting: 20}, worker=other)
    factory.work({factory.fitting: 10})
    assert [(w["worker_code"], Decimal(w["work"][0]["quantity"])) for w in report(factory)] == [("W-1", 10), ("W-2", 20)]


def test_amounts_need_permission(factory, test_supervisor, db):
    factory.work({factory.fitting: 450, factory.packing: 200})
    assert Decimal(report(factory)[0]["work_amount"]) == 1100

    [hidden] = report(factory, headers=factory.supervisor)
    assert hidden["work_amount"] is None
    assert [w["amount"] for w in hidden["work"]] == [None, None]

    test_supervisor.can_pay = True
    db.commit()
    assert Decimal(report(factory, headers=factory.supervisor)[0]["work_amount"]) == 1100
