import logging
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_password_hash
from app.models.master_data import (
    Component,
    Product,
    ProductSize,
    WorkType,
    Worker,
    WorkerStatus,
)
from app.models.user import User, UserRole
from app.repositories.master_data import (
    ComponentRepository,
    ProductRepository,
    WorkTypeRepository,
    WorkerRepository,
)
from app.repositories.user import UserRepository

logger = logging.getLogger(__name__)


def init_db(db: Session) -> None:
    # 1. Users & Roles
    user_repo = UserRepository(db)

    owner = user_repo.get_by_email(settings.FIRST_SUPERUSER_EMAIL)
    if not owner:
        owner = User(
            email=settings.FIRST_SUPERUSER_EMAIL.strip().lower(),
            full_name="System Owner",
            hashed_password=get_password_hash(settings.FIRST_SUPERUSER_PASSWORD),
            role=UserRole.OWNER,
            is_active=True,
        )
        user_repo.create(owner)
        logger.info(f"Created initial owner user: {owner.email}")

    supervisor = user_repo.get_by_email(settings.FIRST_SUPERVISOR_EMAIL)
    if not supervisor:
        supervisor = User(
            email=settings.FIRST_SUPERVISOR_EMAIL.strip().lower(),
            full_name="Default Supervisor",
            hashed_password=get_password_hash(settings.FIRST_SUPERVISOR_PASSWORD),
            role=UserRole.SUPERVISOR,
            is_active=True,
        )
        user_repo.create(supervisor)
        logger.info(f"Created initial supervisor user: {supervisor.email}")

    # 2. Master Data - Products & Sizes
    prod_repo = ProductRepository(db)
    prod_a = prod_repo.get_by_code("PROD-A")
    if not prod_a:
        prod_a = Product(
            code="PROD-A",
            name="Product A",
            description="Primary manufacturing product line",
            is_active=True,
        )
        prod_a = prod_repo.create(prod_a)
        for size_str in ["6", "8", "10"]:
            prod_repo.add_size(prod_a.id, size_str)
        logger.info("Created initial Product A with sizes 6, 8, 10")

    # 3. Master Data - Components
    comp_repo = ComponentRepository(db)
    initial_components = [
        ("CAP", "Cap", "PCS"),
        ("WASHER", "Washer", "PCS"),
        ("MAIN_PIECE", "Main Piece", "PCS"),
    ]
    for code, name, unit in initial_components:
        comp = comp_repo.get_by_code(code)
        if not comp:
            comp = Component(
                code=code,
                name=name,
                default_unit=unit,
                is_active=True,
            )
            comp_repo.create(comp)
            logger.info(f"Created initial component: {name}")

    # 4. Master Data - Workers
    worker_repo = WorkerRepository(db)
    initial_workers = [
        ("W-001", "Ram", "+919876543210"),
        ("W-002", "Shyam", "+919876543211"),
    ]
    for code, name, phone in initial_workers:
        w = worker_repo.get_by_code(code)
        if not w:
            w = Worker(
                worker_code=code,
                name=name,
                phone=phone,
                status=WorkerStatus.ACTIVE,
            )
            worker_repo.create(w)
            logger.info(f"Created initial worker: {name}")

    # 5. Master Data - Work Types & Rates
    wt_repo = WorkTypeRepository(db)
    from app.models.daily_work import WorkRate
    from app.repositories.daily_work import WorkRateRepository
    from datetime import date
    from decimal import Decimal

    rate_repo = WorkRateRepository(db)
    initial_operations = [
        ("SEGREGATION", "Segregation", Decimal("1.00")),
        ("FITTING", "Fitting", Decimal("2.50")),
        ("GOLI", "Goli", Decimal("1.50")),
        ("BOLT", "Bolt", Decimal("1.20")),
    ]
    for code, name, default_rate in initial_operations:
        wt = wt_repo.get_by_code(code)
        if not wt:
            wt = WorkType(
                code=code,
                name=name,
                is_active=True,
            )
            wt = wt_repo.create(wt)
            logger.info(f"Created initial work type: {name}")

        if wt.id not in rate_repo.get_applicable_rates([wt.id], on_date=date.today()):
            new_rate = WorkRate(
                work_type_id=wt.id,
                rate=default_rate,
                is_active=True,
            )
            rate_repo.create(new_rate)
            logger.info(f"Configured initial rate for {name}: {default_rate}")


def init_db_if_empty(db: Session) -> bool:
    """Seed only a new database, so a restart never brings back defaults the owner changed."""
    if db.query(User).first():
        return False
    init_db(db)
    return True
