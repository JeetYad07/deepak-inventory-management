import re
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Dict, List, Optional, Tuple
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException
from openpyxl import Workbook, load_workbook
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.master_data import Component, Product, ProductSize, Worker
from app.schemas.excel_import import ImportNote, ImportResult
from app.schemas.master_data import ComponentCreate, ProductCreate, ProductSizeCreate, WorkerCreate
from app.services.excel import add_sheet, to_bytes

MOST_BYTES = 2 * 1024 * 1024
MOST_UNPACKED = 50 * 1024 * 1024
MOST_ROWS = 1000
LONGEST_PHONE = 50
HEAVIEST_PIECE = Decimal(10**7)  # what the database column holds
UNITS = ("PCS", "KG", "GRAM", "METER", "LITRE")
HEADINGS = {
    "Workers": ["Name", "Phone", "Joining date", "Notes"],
    "Materials": ["Name", "Unit"],
    "Products": ["Product", "Size", "Piece weight in grams"],
}
# Every column a person types words, phones or dates in. Excel would otherwise drop the first 0 of a phone,
# turn a size such as 10-12 into a date, and read 05/06 as 6 May where that is the custom.
TEXT_COLUMNS = {"Workers": 4, "Materials": 2, "Products": 2}
HOW_TO_FILL = [
    "Fill in the sheets Workers, Materials and Products. Leave a sheet empty if you do not need it.",
    "Do not change the headings in the first row.",
    "Workers: only the name is needed. Write a phone number if two workers have the same name.",
    "Joining date: write it like 31/12/2026.",
    f"Materials: the unit is one of {', '.join(UNITS)}. Empty means PCS.",
    "Products: one row for each size. Repeat the product's name for its other sizes.",
    "Codes are made by the app.",
    "What is already in the app is left out, never changed.",
]


class Mistake(Exception):
    """Something in one row that the person has to correct."""


class AlreadyThere(Exception):
    """The row's record is in the app, so there is nothing to add."""


def template() -> bytes:
    book = Workbook(write_only=True)
    for title, headings in HEADINGS.items():
        add_sheet(book, title, headings, [])
    add_sheet(book, "How to fill", ["How to fill this file"], [[line] for line in HOW_TO_FILL])
    # Only a normal workbook can format cells that are still empty
    filled = load_workbook(BytesIO(to_bytes(book)))
    for title, columns in TEXT_COLUMNS.items():
        for row in range(2, MOST_ROWS + 2):
            for column in range(1, columns + 1):
                filled[title].cell(row, column).number_format = "@"
    filled["How to fill"].column_dimensions["A"].width = 95
    return to_bytes(filled)


def read_sheets(content: bytes) -> Dict[str, List[Tuple[int, tuple]]]:
    """The filled rows of each known sheet, with their numbers in Excel."""
    if len(content) > MOST_BYTES:
        raise _refuse("The file is too large. Use 2 MB or less.")
    try:
        with ZipFile(BytesIO(content)) as packed:
            unpacked = sum(part.file_size for part in packed.infolist())
    except BadZipFile:
        raise _refuse("This file cannot be read. Save it as .xlsx and try again.")
    if unpacked > MOST_UNPACKED:
        raise _refuse("The file is too large. Use 2 MB or less.")
    try:
        book = load_workbook(BytesIO(content), read_only=True, data_only=True)
        found = {sheet.title: _rows(sheet) for sheet in book.worksheets if sheet.title in HEADINGS}
    except HTTPException:
        raise
    except Exception:  # a damaged file can fail in any part of the reader
        raise _refuse("This file cannot be read. Save it as .xlsx and try again.")
    if not found:
        raise _refuse("This is not the app's Excel template. Download it and fill that in.")
    return found


def _rows(sheet) -> List[Tuple[int, tuple]]:
    headings = HEADINGS[sheet.title]
    rows = []
    for number, cells in enumerate(sheet.iter_rows(max_col=len(headings), values_only=True), start=1):
        cells = tuple(cells) + (None,) * (len(headings) - len(cells))
        if number == 1:
            if [str(c or "").strip() for c in cells] != headings:
                raise _refuse("This is not the app's Excel template. Download it and fill that in.")
        elif any(c is not None and str(c).strip() for c in cells):
            if len(rows) == MOST_ROWS:
                raise _refuse("Too many rows. Use 1000 or fewer in each sheet.")
            rows.append((number, cells))
    return rows


def _refuse(message: str) -> HTTPException:
    return HTTPException(status_code=400, detail=message)


def _text(value) -> str:
    if isinstance(value, (date, time)):  # a datetime is a date too
        raise Mistake("Excel changed this to a date. Make the cell text and type it again.")
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # Excel keeps every number as a decimal
    return "" if value is None else str(value).strip()


def _date(value) -> Optional[date]:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _text(value)
    if not text:
        return None
    for form in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, form).date()
        except ValueError:
            pass
    raise Mistake("Date is not clear. Write it like 31/12/2026.")


def _weight(value) -> Optional[Decimal]:
    text = _text(value)
    if not text:
        return None
    try:
        weight = Decimal(text)
        if 0 < weight < HEAVIEST_PIECE:  # also refuses nan, by raising
            weight = weight.quantize(Decimal("0.001"))
            if 0 < weight < HEAVIEST_PIECE:
                return weight
    except InvalidOperation:
        pass
    raise Mistake("Piece weight must be a number above 0.")


def _phone_key(phone: Optional[str]) -> str:
    """The same number however it is written: +91 98765 43210, 098765-43210 or 9876543210."""
    digits = re.sub(r"\D", "", phone or "")
    return re.sub(r"^(91|0)(?=\d{10}$)", "", digits) or (phone or "").strip()


def _checked(schema, **values):
    """Applies the limits the setup screens have. Everything else was checked before."""
    try:
        return schema(**values)
    except ValidationError:
        raise Mistake("This text is too long.")


def _new_codes(prefix: str, used: List[str]):
    """The codes the setup screens would give next, without a query for each."""
    taken, number = set(used), len(used)
    while True:
        number += 1
        code = f"{prefix}-{number:03d}"
        if code not in taken:
            yield code


class ImportService:
    def __init__(self, db: Session):
        self.db = db

    def run(self, content: bytes, save: bool) -> ImportResult:
        sheets = read_sheets(content)
        self.skipped: List[ImportNote] = []
        self.mistakes: List[ImportNote] = []
        self.sizes: List[Tuple[Product, ProductSize]] = []
        workers = self._each("Workers", sheets, self._worker_reader())
        materials = self._each("Materials", sheets, self._material_reader())
        products = [p for p in self._each("Products", sheets, self._product_reader()) if p]
        saved = save and not self.mistakes
        if saved:
            self._save(workers + materials + products)
        return ImportResult(
            workers=len(workers),
            materials=len(materials),
            products=len(products),
            sizes=len(self.sizes),
            skipped=self.skipped,
            mistakes=self.mistakes,
            saved=saved,
        )

    def _save(self, new: list) -> None:
        """Everything or nothing."""
        try:
            self.db.add_all(new)
            # Only now, so that a preview never changes a product that is already saved
            for product, size in self.sizes:
                product.sizes.append(size)
            self.db.flush()
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def _each(self, sheet: str, sheets: dict, read) -> list:
        made = []
        for number, cells in sheets.get(sheet, []):
            try:
                made.append(read(*cells))
            except Mistake as mistake:
                self.mistakes.append(ImportNote(sheet=sheet, row=number, message=str(mistake)))
            except AlreadyThere:
                self.skipped.append(ImportNote(sheet=sheet, row=number, message="Already in the app."))
        return made

    def _worker_reader(self):
        rows = self.db.execute(select(Worker.worker_code, Worker.name, Worker.phone)).all()
        known = {(r.name.strip().lower(), _phone_key(r.phone)) for r in rows}
        names = {name for name, _ in known}
        without_phone = {name for name, phone in known if not phone}
        codes = _new_codes("W", [r.worker_code for r in rows])
        seen = set()

        def read(name, phone, joined, notes) -> Worker:
            name, phone, notes = _text(name), _text(phone), _text(notes)
            if not name:
                raise Mistake("Name is missing.")
            key = (name.lower(), _phone_key(phone))
            if key in known:
                raise AlreadyThere
            if key in seen:
                raise Mistake("Repeated in this file.")
            # Most likely the same person, and a second record would split their work and wages
            if name.lower() in (without_phone if phone else names):
                raise Mistake(
                    "A worker with this name is already in the app. Write the same phone number in both places."
                )
            if len(phone) > LONGEST_PHONE:
                raise Mistake("This text is too long.")
            data = _checked(WorkerCreate, name=name, phone=phone or None, joining_date=_date(joined), notes=notes or None)
            seen.add(key)
            return Worker(worker_code=next(codes), **data.model_dump(exclude={"worker_code"}))

        return read

    def _material_reader(self):
        # Switched-off ones first, so that one in use with the same name wins
        rows = self.db.execute(
            select(Component.code, Component.name, Component.default_unit).order_by(Component.is_active)
        ).all()
        known = {r.name.strip().lower(): r.default_unit for r in rows}
        codes = _new_codes("M", [r.code for r in rows])
        seen = set()

        def read(name, unit) -> Component:
            name, unit = _text(name), _text(unit).upper()
            if not name:
                raise Mistake("Name is missing.")
            if unit and unit not in UNITS:
                raise Mistake(f"Unit must be one of {', '.join(UNITS)}.")
            key = name.lower()
            if key in known:
                if unit and unit != known[key]:
                    raise Mistake(f"This material is already saved with the unit {known[key]}.")
                raise AlreadyThere
            if key in seen:
                raise Mistake("Repeated in this file.")
            data = _checked(ComponentCreate, name=name, default_unit=unit or "PCS")
            seen.add(key)
            return Component(code=next(codes), **data.model_dump(exclude={"code"}))

        return read

    def _product_reader(self):
        saved = self.db.scalars(select(Product).options(selectinload(Product.sizes)).order_by(Product.is_active)).all()
        products = {p.name.strip().lower(): p for p in saved}
        known = {(name, s.size_name.strip().lower()) for name, p in products.items() for s in p.sizes}
        codes = _new_codes("P", [p.code for p in saved])
        seen = set()

        def read(name, size, weight) -> Optional[Product]:
            """The product if it is new. Its sizes are kept apart until they are saved."""
            name, size = _text(name), _text(size)
            if not name:
                raise Mistake("Name is missing.")
            if not size:
                raise Mistake("Size is missing.")
            key = (name.lower(), size.lower())
            if key in known:
                raise AlreadyThere
            if key in seen:
                raise Mistake("Repeated in this file.")
            data = _checked(ProductSizeCreate, size_name=size, piece_weight_grams=_weight(weight))
            product = products.get(key[0])
            new = None
            if product is None:
                checked = _checked(ProductCreate, name=name)
                new = product = Product(code=next(codes), name=checked.name, is_active=True)
                products[key[0]] = product
            self.sizes.append((product, ProductSize(**data.model_dump())))
            seen.add(key)
            return new

        return read
