import uuid
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_current_active_user,
    may_pay,
    require_owner,
    require_payer,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.daily_work import (
    EndedRates,
    OwnRateScope,
    WageSlip,
    WorkRateCreate,
    WorkRateResponse,
    WorkRateUpdate,
    WorkerEarningsResponse,
    WorkerPaymentCancel,
    WorkerPaymentCreate,
    WorkerPaymentResponse,
)
from app.services.daily_work_service import DailyWorkService
from app.services.excel import XLSX
from app.services.export_service import ExportService

# Router for /work-rates
rates_router = APIRouter()

# Router for /worker-payments and /workers/{id}/...
payments_router = APIRouter()


@rates_router.get("", response_model=List[WorkRateResponse], summary="List work rates")
def list_work_rates(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    work_type_id: Optional[uuid.UUID] = Query(None),
    active_only: bool = Query(False),
) -> List[WorkRateResponse]:
    service = DailyWorkService(db)
    return service.list_work_rates(work_type_id=work_type_id, active_only=active_only)


@rates_router.post("", response_model=WorkRateResponse, status_code=status.HTTP_201_CREATED, summary="Create a new work rate (Owner only)")
def create_work_rate(
    data: WorkRateCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> WorkRateResponse:
    service = DailyWorkService(db)
    return service.create_work_rate(data)


@rates_router.post("/end-own", response_model=EndedRates, summary="Return a product or size to the normal rate (Owner only)")
def end_own_rates(
    data: OwnRateScope,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> EndedRates:
    """Work already saved keeps the rate it was saved with."""
    return DailyWorkService(db).end_own_rates(data)


@rates_router.put("/{id}", response_model=WorkRateResponse, summary="Update work rate (Owner only)")
def update_work_rate(
    id: uuid.UUID,
    data: WorkRateUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> WorkRateResponse:
    service = DailyWorkService(db)
    return service.update_work_rate(id, data)


@payments_router.post("/worker-payments", response_model=WorkerPaymentResponse, status_code=status.HTTP_201_CREATED, summary="Record a worker payment")
def create_worker_payment(
    data: WorkerPaymentCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_payer)],
) -> WorkerPaymentResponse:
    service = DailyWorkService(db)
    return service.record_payment(data, current_user.id)


@payments_router.post("/worker-payments/{id}/cancel", response_model=WorkerPaymentResponse, summary="Cancel a wrong payment (Owner only)")
def cancel_worker_payment(
    id: uuid.UUID,
    data: WorkerPaymentCancel,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_owner)],
) -> WorkerPaymentResponse:
    """It stays in the list with the reason, and counts in no total."""
    return DailyWorkService(db).cancel_payment(id, data.reason, current_user.id)


@payments_router.get("/workers/{id}/payments", response_model=List[WorkerPaymentResponse], summary="Get worker payment history")
def list_worker_payments(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_payer)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> List[WorkerPaymentResponse]:
    service = DailyWorkService(db)
    return service.list_payments(id, skip=skip, limit=limit)


@payments_router.get("/workers/{id}/wage-slip", response_model=WageSlip, summary="One month of a worker's wages, in totals")
def get_wage_slip(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_payer)],
    month: Annotated[str, Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$", description="Like 2026-12")],
) -> WageSlip:
    return DailyWorkService(db).wage_slip(id, month)


@payments_router.get("/workers/{id}/monthly-work.xlsx", response_class=Response, summary="One month of a worker's work, as an Excel file")
def export_worker_month(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    month: Annotated[str, Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$", description="Like 2026-12")],
) -> Response:
    return Response(
        ExportService(db).worker_month(id, month, with_amounts=may_pay(current_user)),
        media_type=XLSX,
        headers={"Content-Disposition": f'attachment; filename="work-{month}.xlsx"'},
    )


@payments_router.get("/workers/{id}/earnings", response_model=WorkerEarningsResponse, summary="Get worker earnings and balance summary")
def get_worker_earnings(
    id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_payer)],
) -> WorkerEarningsResponse:
    service = DailyWorkService(db)
    return service.get_worker_earnings(id)
