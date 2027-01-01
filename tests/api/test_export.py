from datetime import datetime
from io import BytesIO

import pytest
from openpyxl import load_workbook
from report_data import A, DAY, Factory

GIVEN = ["Date", "Issue number", "Worker code", "Worker", "Product", "Size", "Material", "Quantity", "Unit"]
WORK = ["Date", "Worker code", "Worker", "Product", "Size", "Type of work", "Pieces", "Unit", "Rate", "Amount"]
SUMMARY = ["Worker code", "Worker", "What", "Product", "Size", "Material or work", "Quantity", "Unit", "Amount"]


@pytest.fixture
def factory(client, owner_headers, supervisor_headers):
    return Factory(client, owner_headers, supervisor_headers)


def export(factory, start=DAY, end=DAY, headers=None):
    return factory.client.get(
        f"{A}/reports/daily-workers.xlsx", headers=headers or factory.owner, params={"start": start, "end": end}
    )


def sheets(response):
    assert response.status_code == 200, response.text
    return load_workbook(BytesIO(response.content))


def rows(sheet):
    return [list(r) for r in sheet.iter_rows(values_only=True)]


def test_sheets_and_values(factory):
    issue = factory.give(factory.body, 500)
    factory.move(issue, RETURN=20, CONSUMPTION=400, SCRAP=5)
    factory.work({factory.fitting: 450})
    response = export(factory)
    assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert f'filename="factory-report-{DAY}-to-{DAY}.xlsx"' in response.headers["content-disposition"]
    book = sheets(response)
    assert book.sheetnames == ["Material given", "Work done", "Worker summary"]
    day = datetime(2026, 11, 20)
    given, work, summary = (rows(s) for s in book)
    assert given[0] == GIVEN and work[0] == WORK and summary[0] == SUMMARY
    assert given[1][0] == day and given[1][2:] == ["W-1", "Ramesh", "Pen", "10ml", "Body", 500, "PCS"]
    assert work[1:] == [[day, "W-1", "Ramesh", "Pen", "10ml", "Fitting", 450, "PCS", 2, 900]]
    assert [(r[2], r[5], r[6], r[8]) for r in summary[1:]] == [
        ("Given", "Body", 500, None),
        ("Work", "Fitting", 450, 900),
        ("Used", "Body", 400, None),
        ("Returned", "Body", 20, None),
        ("Scrap", "Body", 5, None),
    ]
    assert book["Work done"]["A2"].is_date


def test_range_includes_both_ends(factory):
    for n in (18, 19, 20, 21):
        factory.give(factory.body, n, day=f"2026-11-{n}")
        factory.work({factory.fitting: n}, day=f"2026-11-{n}")
    book = sheets(export(factory, "2026-11-19", "2026-11-20"))
    assert [r[7] for r in rows(book["Material given"])[1:]] == [19, 20]
    assert [r[6] for r in rows(book["Work done"])[1:]] == [19, 20]
    assert [r[6] for r in rows(book["Worker summary"])[1:]] == [39, 39]


def test_no_amounts_without_permission(factory):
    factory.work({factory.fitting: 450})
    for sheet in sheets(export(factory, headers=factory.supervisor)):
        assert not {"Rate", "Amount"} & set(rows(sheet)[0])
        assert all(len(r) == len(rows(sheet)[0]) for r in rows(sheet))


def test_formula_name_stays_text(factory):
    factory.give(factory.body, 1, worker=factory.worker("=1+1", "W-2"))
    book = sheets(export(factory))
    for cell in (book["Material given"]["D2"], book["Worker summary"]["B2"]):
        assert (cell.value, cell.data_type) == ("=1+1", "s")


def test_empty_range_still_opens(factory):
    assert [len(rows(s)) for s in sheets(export(factory))] == [1, 1, 1]


def test_bad_ranges(factory):
    backwards = export(factory, "2026-11-20", "2026-11-19")
    assert (backwards.status_code, backwards.json()["detail"]) == (422, "The last day is before the first day.")
    long = export(factory, "2026-01-01", "2027-01-02")
    assert (long.status_code, long.json()["detail"]) == (422, "Choose 366 days or fewer.")
    assert export(factory, "2026-01-01", "2027-01-01").status_code == 200


def test_control_characters_do_not_break_the_file(factory):
    factory.give(factory.body, 1, worker=factory.worker("Ram\x07u", "W-2"))
    assert sheets(export(factory))["Material given"]["D2"].value == "Ramu"
