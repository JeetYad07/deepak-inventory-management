# Import all models here so that Alembic and SQLAlchemy can discover them
from app.models.base import Base, TimestampMixin
from app.models.user import User, UserRole
from app.models.master_data import (
    Component,
    Product,
    ProductSize,
    WorkType,
    Worker,
    WorkerStatus,
)
from app.models.inventory import (
    AdjustmentStatus,
    ComponentStock,
    MaterialIssue,
    MaterialIssueItem,
    MaterialMovementType,
    MaterialReturn,
    MaterialReturnItem,
    ProcessingBatch,
    ProcessingOutput,
    SegregationBatch,
    SegregationItem,
    SegregationStatus,
    StockAdjustment,
    StockTransaction,
    StockTransactionType,
)
from app.models.daily_work import (
    DailyWorkEntry,
    EntryMethod,
    PaymentMode,
    WorkRate,
    WorkerPayment,
)
from app.models.numbering import NumberSequence
from app.models.recipe import RecipeItem
from app.models.production import (
    PackingRecord,
    ProductionBatch,
    ProductionBatchStatus,
    QualityRecord,
)

__all__ = [
    "Base",
    "TimestampMixin",
    "User",
    "UserRole",
    "Product",
    "ProductSize",
    "Component",
    "Worker",
    "WorkerStatus",
    "WorkType",
    "StockTransactionType",
    "SegregationStatus",
    "MaterialMovementType",
    "AdjustmentStatus",
    "ProcessingBatch",
    "ProcessingOutput",
    "SegregationBatch",
    "SegregationItem",
    "ComponentStock",
    "StockTransaction",
    "MaterialIssue",
    "MaterialIssueItem",
    "MaterialReturn",
    "MaterialReturnItem",
    "StockAdjustment",
    "DailyWorkEntry",
    "EntryMethod",
    "PaymentMode",
    "WorkRate",
    "WorkerPayment",
    "ProductionBatch",
    "ProductionBatchStatus",
    "QualityRecord",
    "PackingRecord",
    "NumberSequence",
    "RecipeItem",
]
