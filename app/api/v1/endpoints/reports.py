import uuid
from datetime import date
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, may_pay, require_payer
from app.db.session import get_db
from app.models.user import User
from app.schemas.daily_report import WorkerReport
from app.schemas.reports import (
    DailyProductionSummaryItem,
    InventoryReportItem,
    MonthlyProductionSummaryItem,
    OperationWiseWorkItem,
    PackingReportItem,
    SizeWiseProductionItem,
    WorkerEarningsSummaryItem,
    WorkerHeldStockReportItem,
    WorkerWiseWorkItem,
)
from app.services.daily_report_service import DailyReportService
from app.services.excel import XLSX
from app.services.export_service import ExportService
from app.services.reports_service import ReportsService

router = APIRouter()

MOST_EXPORT_DAYS = 366


@router.get("/daily-production", response_model=List[DailyProductionSummaryItem], summary="Daily production summary report")
def get_daily_production_report(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    product_id: Optional[uuid.UUID] = Query(None),
    product_size_id: Optional[uuid.UUID] = Query(None),
) -> List[DailyProductionSummaryItem]:
    service = ReportsService(db)
    return service.get_daily_production(
        start_date=start_date,
        end_date=end_date,
        product_id=product_id,
        product_size_id=product_size_id,
    )


@router.get("/monthly-production", response_model=List[MonthlyProductionSummaryItem], summary="Monthly production summary report")
def get_monthly_production_report(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    product_id: Optional[uuid.UUID] = Query(None),
) -> List[MonthlyProductionSummaryItem]:
    service = ReportsService(db)
    return service.get_monthly_production(
        start_date=start_date,
        end_date=end_date,
        product_id=product_id,
    )


@router.get("/size-wise-production", response_model=List[SizeWiseProductionItem], summary="Size-wise production report")
def get_size_wise_production_report(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    product_id: Optional[uuid.UUID] = Query(None),
    product_size_id: Optional[uuid.UUID] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
) -> List[SizeWiseProductionItem]:
    service = ReportsService(db)
    return service.get_size_wise_production(
        product_id=product_id,
        product_size_id=product_size_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/worker-wise-work", response_model=List[WorkerWiseWorkItem], summary="Worker productivity report")
def get_worker_wise_work_report(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_payer)],
    worker_id: Optional[uuid.UUID] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
) -> List[WorkerWiseWorkItem]:
    service = ReportsService(db)
    return service.get_worker_wise_work(
        worker_id=worker_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/operation-wise-work", response_model=List[OperationWiseWorkItem], summary="Operation-wise quantities and amounts report")
def get_operation_wise_work_report(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    work_type_id: Optional[uuid.UUID] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
) -> List[OperationWiseWorkItem]:
    service = ReportsService(db)
    return service.get_operation_wise_work(
        work_type_id=work_type_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/inventory", response_model=List[InventoryReportItem], summary="Component warehouse inventory report")
def get_inventory_report(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    product_id: Optional[uuid.UUID] = Query(None),
    product_size_id: Optional[uuid.UUID] = Query(None),
    component_id: Optional[uuid.UUID] = Query(None),
) -> List[InventoryReportItem]:
    service = ReportsService(db)
    return service.get_inventory_report(
        product_id=product_id,
        product_size_id=product_size_id,
        component_id=component_id,
    )


@router.get("/worker-held-stock", response_model=List[WorkerHeldStockReportItem], summary="Worker-held component stock report")
def get_worker_held_stock_report(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    worker_id: Optional[uuid.UUID] = Query(None),
) -> List[WorkerHeldStockReportItem]:
    service = ReportsService(db)
    return service.get_worker_held_stock(worker_id=worker_id)


@router.get("/packing", response_model=List[PackingReportItem], summary="Finished goods packing report")
def get_packing_report(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    product_id: Optional[uuid.UUID] = Query(None),
    product_size_id: Optional[uuid.UUID] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
) -> List[PackingReportItem]:
    service = ReportsService(db)
    return service.get_packing_report(
        product_id=product_id,
        product_size_id=product_size_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/worker-earnings", response_model=List[WorkerEarningsSummaryItem], summary="Worker earnings and payments report")
def get_worker_earnings_report(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_payer)],
    worker_id: Optional[uuid.UUID] = Query(None),
) -> List[WorkerEarningsSummaryItem]:
    service = ReportsService(db)
    return service.get_worker_earnings_report(worker_id=worker_id)


@router.get("/daily-workers", response_model=List[WorkerReport], summary="What each worker was given and made on a day")
def get_daily_workers(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    day: Annotated[date, Query()],
) -> List[WorkerReport]:
    return DailyReportService(db).workers(day, day, with_amounts=may_pay(current_user))


@router.get("/daily-workers.xlsx", response_class=Response, summary="Material given and work done, as an Excel file")
def export_daily_workers(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    start: Annotated[date, Query()],
    end: Annotated[date, Query()],
) -> Response:
    if end < start:
        raise HTTPException(status_code=422, detail="The last day is before the first day.")
    if (end - start).days >= MOST_EXPORT_DAYS:
        raise HTTPException(status_code=422, detail="Choose 366 days or fewer.")
    return Response(
        ExportService(db).daily_workers(start, end, with_amounts=may_pay(current_user)),
        media_type=XLSX,
        headers={"Content-Disposition": f'attachment; filename="factory-report-{start}-to-{end}.xlsx"'},
    )


@router.get("/monthly-salary.xlsx", response_class=Response, summary="Every worker's salary for a month, as an Excel file")
def export_monthly_salary(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_payer)],
    month: Annotated[str, Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$", description="Like 2026-12")],
) -> Response:
    return Response(
        ExportService(db).monthly_salary(month),
        media_type=XLSX,
        headers={"Content-Disposition": f'attachment; filename="salary-{month}.xlsx"'},
    )
