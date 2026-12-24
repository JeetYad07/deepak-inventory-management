from fastapi import APIRouter
from app.api.v1.endpoints import (
    auth,
    components,
    daily_work,
    dashboard,
    inventory,
    material_issues,
    packing,
    processing,
    production,
    products,
    rates_and_payments,
    reports,
    segregation,
    setup,
    stock_adjustments,
    work_types,
    worker_stock,
    workers,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(products.router, prefix="/products", tags=["Products"])
api_router.include_router(components.router, prefix="/components", tags=["Components"])
api_router.include_router(workers.router, prefix="/workers", tags=["Workers"])
api_router.include_router(worker_stock.router, prefix="/workers", tags=["Workers"])
api_router.include_router(work_types.router, prefix="/work-types", tags=["Work Types"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])
api_router.include_router(setup.router, prefix="/setup", tags=["Factory Setup"])
api_router.include_router(processing.router, prefix="/processing-batches", tags=["Machine Processing"])
api_router.include_router(segregation.router, prefix="/segregation-batches", tags=["Segregation"])
api_router.include_router(inventory.router, prefix="/inventory", tags=["Inventory"])
api_router.include_router(material_issues.router, prefix="/material-issues", tags=["Material Issues"])
api_router.include_router(stock_adjustments.router, prefix="/stock-adjustments", tags=["Stock Adjustments"])
api_router.include_router(daily_work.router, prefix="/daily-work", tags=["Daily Work"])
api_router.include_router(rates_and_payments.rates_router, prefix="/work-rates", tags=["Work Rates"])
api_router.include_router(rates_and_payments.payments_router, tags=["Worker Payments"])
api_router.include_router(production.router, prefix="/production-batches", tags=["Production & Quality"])
api_router.include_router(packing.router, prefix="/packing-records", tags=["Packing"])
api_router.include_router(reports.router, prefix="/reports", tags=["Reports"])
