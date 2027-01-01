from datetime import date
from typing import Annotated
from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.dependencies import require_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.excel_import import ImportResult
from app.schemas.setup import SetupSummary
from app.services.excel import XLSX
from app.services.import_service import MOST_BYTES, ImportService, template
from app.services.setup_service import SetupService

router = APIRouter()


@router.get("/summary", response_model=SetupSummary, summary="What is set up and what is missing (Owner only)")
def get_setup_summary(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
    today: Annotated[date, Query(description="Today where the factory is, because the server's day may differ")],
) -> SetupSummary:
    return SetupService(db).summary(today)


@router.get("/import/template", response_class=Response, summary="The empty Excel file to fill in (Owner only)")
def get_import_template(current_user: Annotated[User, Depends(require_owner)]) -> Response:
    return Response(
        template(),
        media_type=XLSX,
        headers={"Content-Disposition": 'attachment; filename="factory-import.xlsx"'},
    )


@router.post("/import", response_model=ImportResult, summary="Check an Excel file, and add what is new (Owner only)")
def import_excel(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
    file: Annotated[UploadFile, File()],
    save: Annotated[bool, Query(description="Save it, unless a row has a mistake. Otherwise only look.")] = False,
) -> ImportResult:
    return ImportService(db).run(file.file.read(MOST_BYTES + 1), save)
