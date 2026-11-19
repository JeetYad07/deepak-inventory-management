import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class DailyProductionSummaryItem(BaseModel):
    production_date: date
    product_id: uuid.UUID
    product_name: str
    product_size_id: uuid.UUID
    size_name: str
    total_batches: int
    total_produced_quantity: Decimal
    total_accepted_quantity: Decimal
    total_rejected_quantity: Decimal
    total_pending_quantity: Decimal


class MonthlyProductionSummaryItem(BaseModel):
    month: str  # YYYY-MM
    product_id: uuid.UUID
    product_name: str
    total_batches: int
    total_produced_quantity: Decimal
    total_accepted_quantity: Decimal
    total_rejected_quantity: Decimal


class SizeWiseProductionItem(BaseModel):
    product_id: uuid.UUID
    product_name: str
    product_size_id: uuid.UUID
    size_name: str
    total_batches: int
    total_produced_quantity: Decimal
    total_accepted_quantity: Decimal
    total_rejected_quantity: Decimal


class WorkerWiseWorkItem(BaseModel):
    worker_id: uuid.UUID
    worker_code: str
    worker_name: str
    total_entries: int
    total_quantity: Decimal
    total_earnings: Decimal


class OperationWiseWorkItem(BaseModel):
    work_type_id: uuid.UUID
    work_type_code: str
    work_type_name: str
    total_entries: int
    total_quantity: Decimal
    total_amount: Decimal


class InventoryReportItem(BaseModel):
    product_id: uuid.UUID
    product_name: str
    product_size_id: uuid.UUID
    size_name: str
    component_id: uuid.UUID
    component_name: str
    available_stock: Decimal
    unit: str


class WorkerHeldStockReportItem(BaseModel):
    worker_id: uuid.UUID
    worker_name: str
    product_id: uuid.UUID
    product_name: str
    product_size_id: uuid.UUID
    size_name: str
    component_id: uuid.UUID
    component_name: str
    total_issued: Decimal
    total_returned: Decimal
    total_consumed: Decimal
    total_scrapped: Decimal
    outstanding_quantity: Decimal
    unit: str


class PackingReportItem(BaseModel):
    packing_date: date
    product_id: uuid.UUID
    product_name: str
    product_size_id: uuid.UUID
    size_name: str
    total_records: int
    total_bags: int
    total_weight_kg: Decimal


class WorkerEarningsSummaryItem(BaseModel):
    worker_id: uuid.UUID
    worker_code: str
    worker_name: str
    total_earned: Decimal
    total_paid: Decimal
    outstanding_balance: Decimal
