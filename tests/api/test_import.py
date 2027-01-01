from datetime import date, datetime
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from openpyxl import Workbook, load_workbook
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.models.master_data import Worker

A = "/api/v1"
HEADINGS = {
    "Workers": ["Name", "Phone", "Joining date", "Notes"],
    "Materials": ["Name", "Unit"],
    "Products": ["Product", "Size", "Piece weight in grams"],
}


def book(**sheets) -> bytes:
    made = Workbook()
    made.remove(made.active)
    for title, rows in sheets.items():
        sheet = made.create_sheet(title)
        for row in [HEADINGS.get(title, ["Something"]), *rows]:
            sheet.append(row)
    file = BytesIO()
    made.save(file)
    return file.getvalue()


@pytest.fixture
def send(client, owner_headers):
    def send(content: bytes, save=False, headers=owner_headers):
        return client.post(
            f"{A}/setup/import", headers=headers, params={"save": save}, files={"file": ("factory.xlsx", content)}
        )

    return send


@pytest.fixture
def saved(client, owner_headers):
    return lambda what: client.get(f"{A}/{what}", headers=owner_headers, params={"limit": 1000}).json()


def result(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


def counts(r: dict):
    return r["workers"], r["materials"], r["products"], r["sizes"]


GOOD = dict(
    Workers=[["Ramesh", "9876543210", "31/12/2026", "Night"], ["Suresh"]],
    Materials=[["Ink", "kg"]],
    Products=[["Pen", "10ml", 12.5], ["pen", "20ml"]],
)


def test_template_is_accepted_empty(client, owner_headers, send):
    template = client.get(f"{A}/setup/import/template", headers=owner_headers)
    assert template.status_code == 200
    sheets = load_workbook(BytesIO(template.content))
    assert sheets.sheetnames == ["Workers", "Materials", "Products", "How to fill"]
    # Text, or Excel turns a size such as 10-12 into a date and may swap the day and month of a real one
    text = {(s.title, c.column_letter) for s in sheets for c in s[2] if c.number_format == "@"}
    assert text == {("Workers", x) for x in "ABCD"} | {("Materials", x) for x in "AB"} | {("Products", x) for x in "AB"}
    r = result(send(template.content))
    assert counts(r) == (0, 0, 0, 0) and r["mistakes"] == r["skipped"] == []


def test_preview_saves_nothing(send, saved):
    r = result(send(book(**GOOD)))
    assert counts(r) == (2, 1, 1, 2)
    assert (r["saved"], r["mistakes"], r["skipped"]) == (False, [], [])
    assert saved("workers") == saved("components") == saved("products") == []


def test_save_adds_everything(send, saved):
    r = result(send(book(**GOOD), save=True))
    assert r["saved"] is True and counts(r) == (2, 1, 1, 2)
    ramesh, suresh = saved("workers")
    assert {ramesh["worker_code"], suresh["worker_code"]} == {"W-001", "W-002"}
    assert [ramesh[k] for k in ("name", "phone", "joining_date", "notes")] == ["Ramesh", "9876543210", "2026-12-31", "Night"]
    assert (suresh["phone"], suresh["joining_date"]) == (None, None)
    [ink] = saved("components")
    assert (ink["code"], ink["name"], ink["default_unit"]) == ("M-001", "Ink", "KG")
    [pen] = saved("products")
    assert (pen["code"], pen["name"]) == ("P-001", "Pen")
    assert [(s["size_name"], s["piece_weight_grams"]) for s in pen["sizes"]] == [("10ml", "12.500"), ("20ml", None)]


def test_codes_already_used_are_passed_over(client, owner_headers, send, saved):
    client.post(f"{A}/workers", headers=owner_headers, json={"name": "Old", "worker_code": "W-002"})
    result(send(book(Workers=[["New"]]), save=True))
    assert {w["worker_code"] for w in saved("workers")} == {"W-002", "W-003"}


def test_second_import_adds_nothing(send, saved):
    send(book(**GOOD), save=True)
    before = [saved(x) for x in ("workers", "components", "products")]
    r = result(send(book(**GOOD), save=True))
    assert counts(r) == (0, 0, 0, 0) and r["mistakes"] == []
    assert [(n["sheet"], n["row"], n["message"]) for n in r["skipped"]] == [
        (sheet, row, "Already in the app.")
        for sheet, row in (("Workers", 2), ("Workers", 3), ("Materials", 2), ("Products", 2), ("Products", 3))
    ]
    assert [saved(x) for x in ("workers", "components", "products")] == before


def test_one_mistake_saves_nothing(send, saved):
    r = result(send(book(Workers=[["Ramesh"], [None, None, None, None], [None, "123"]]), save=True))
    assert r["saved"] is False
    assert r["mistakes"] == [{"sheet": "Workers", "row": 4, "message": "Name is missing."}]
    assert saved("workers") == []


def test_same_name_other_phone_is_another_worker(send, saved):
    send(book(Workers=[["Ramesh", "111"]]), save=True)
    r = result(send(book(Workers=[["ramesh", "222"], ["RAMESH", "1 1-1"]]), save=True))
    assert r["workers"] == 1 and [n["row"] for n in r["skipped"]] == [3]
    assert sorted(w["phone"] for w in saved("workers")) == ["111", "222"]


@pytest.mark.parametrize("in_app, in_file", [(None, "111"), ("111", None)])
def test_phone_on_one_side_only_never_makes_a_second_worker(send, saved, in_app, in_file):
    send(book(Workers=[["Ramesh", in_app]]), save=True)
    r = result(send(book(Workers=[["Ramesh", in_file]]), save=True))
    assert [n["message"] for n in r["mistakes"]] == [SAME_NAME]
    assert r["saved"] is False and len(saved("workers")) == 1


@pytest.mark.parametrize("phone", ["9876543210", "09876543210", "919876543210", "(98765) 43210"])
def test_one_phone_written_differently_is_one_worker(send, saved, phone):
    send(book(Workers=[["Ramesh", "+91 98765 43210"]]), save=True)
    assert len(result(send(book(Workers=[["Ramesh", phone]]), save=True))["skipped"]) == 1
    assert len(saved("workers")) == 1


@pytest.mark.parametrize("phone", [9876543210, 9876543210.0])
def test_number_phone_is_saved_as_text(send, saved, phone):
    send(book(Workers=[["Ramesh", phone]]), save=True)
    assert saved("workers")[0]["phone"] == "9876543210"


@pytest.mark.parametrize("day", [date(2026, 12, 31), "31/12/2026", "31-12-2026", "2026-12-31"])
def test_dates(send, saved, day):
    send(book(Workers=[["Ramesh", None, day]]), save=True)
    assert saved("workers")[0]["joining_date"] == "2026-12-31"


def test_new_size_joins_existing_product(send, saved):
    send(book(Products=[["Pen", "10ml"]]), save=True)
    r = result(send(book(Products=[["PEN", "10ML"], ["PEN", 20]]), save=True))
    assert counts(r) == (0, 0, 0, 1) and [n["row"] for n in r["skipped"]] == [2]
    [pen] = saved("products")
    assert [s["size_name"] for s in pen["sizes"]] == ["10ml", "20"]


SAME_NAME = "A worker with this name is already in the app. Write the same phone number in both places."
TURNED = "Excel changed this to a date. Make the cell text and type it again."
UNITS = "Unit must be one of PCS, KG, GRAM, METER, LITRE."
WEIGHT = "Piece weight must be a number above 0."


@pytest.mark.parametrize("sheet, rows, message", [
    ("Workers", [[" ", "123"]], "Name is missing."),
    ("Materials", [[None, "KG"]], "Name is missing."),
    ("Products", [[None, "10ml"]], "Name is missing."),
    ("Products", [["Pen"]], "Size is missing."),
    ("Workers", [["Ramesh"], ["ramesh"]], "Repeated in this file."),
    ("Materials", [["Ink"], ["INK"]], "Repeated in this file."),
    ("Products", [["Pen", "10ml"], ["pen", "10ML"]], "Repeated in this file."),
    ("Workers", [["Ramesh", None, "31/02/2026"]], "Date is not clear. Write it like 31/12/2026."),
    ("Workers", [["Ramesh", None, 46387]], "Date is not clear. Write it like 31/12/2026."),
    ("Materials", [["Ink", "BOX"]], UNITS),
    ("Products", [["Pen", "10ml", 0]], WEIGHT),
    ("Products", [["Pen", "10ml", "heavy"]], WEIGHT),
    ("Products", [["Pen", "10ml", "nan"]], WEIGHT),
    ("Products", [["Pen", "10ml", 10**9]], WEIGHT),
    ("Products", [["Pen", datetime(2026, 12, 10)]], TURNED),
    ("Materials", [[datetime(2026, 12, 10)]], TURNED),
    ("Workers", [["R" * 256]], "This text is too long."),
    ("Workers", [["Ramesh", "1" * 51]], "This text is too long."),
    ("Products", [["Pen", "1" * 51]], "This text is too long."),
])
def test_row_mistakes(send, saved, sheet, rows, message):
    r = result(send(book(**{sheet: rows}), save=True))
    assert r["mistakes"] == [{"sheet": sheet, "row": len(rows) + 1, "message": message}]
    assert r["saved"] is False and saved("workers") == saved("components") == saved("products") == []


def test_another_unit_is_not_silently_ignored(send):
    send(book(Materials=[["Ink", "KG"]]), save=True)
    assert result(send(book(Materials=[["Ink", "PCS"]])))["mistakes"][0]["message"] == (
        "This material is already saved with the unit KG."
    )
    assert result(send(book(Materials=[["Ink"]])))["mistakes"] == []


def unpacks_too_large() -> bytes:
    file = BytesIO()
    with ZipFile(file, "w", ZIP_DEFLATED) as z:
        z.writestr("xl/big.xml", b"0" * (50 * 1024 * 1024 + 1))
    return file.getvalue()


@pytest.mark.parametrize("content, message", [
    (lambda: b"Name,Phone\nRamesh,1", "This file cannot be read. Save it as .xlsx and try again."),
    (lambda: book(Other=[["x"]]), "This is not the app's Excel template. Download it and fill that in."),
    (lambda: b"0" * (2 * 1024 * 1024 + 1), "The file is too large. Use 2 MB or less."),
    (unpacks_too_large, "The file is too large. Use 2 MB or less."),
    (lambda: book(Workers=[[f"W{n}"] for n in range(1001)]), "Too many rows. Use 1000 or fewer in each sheet."),
], ids=["text", "other", "large", "bomb", "rows"])
def test_file_errors(send, content, message):
    response = send(content())
    assert (response.status_code, response.json()["detail"]) == (400, message)


def test_changed_headings_are_refused(send):
    made = load_workbook(BytesIO(book(Workers=[["Ramesh", "1"]])))
    made["Workers"]["A1"] = "Phone"
    file = BytesIO()
    made.save(file)
    assert send(file.getvalue()).status_code == 400


def test_failure_while_saving_rolls_back(send, db, monkeypatch):
    content = book(**GOOD)

    def fail():
        raise OperationalError("commit", {}, Exception("lost connection"))

    monkeypatch.setattr(db, "commit", fail)
    assert send(content, save=True).status_code == 500
    assert db.scalar(select(func.count()).select_from(Worker)) == 0


def test_supervisor_is_refused(client, supervisor_headers, send):
    assert client.get(f"{A}/setup/import/template", headers=supervisor_headers).status_code == 403
    assert send(book(**GOOD), headers=supervisor_headers).status_code == 403
