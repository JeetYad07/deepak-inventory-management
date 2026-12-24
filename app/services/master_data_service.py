import uuid
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.master_data import (
    Component,
    Product,
    ProductSize,
    WorkType,
    Worker,
    WorkerStatus,
)
from app.repositories.master_data import (
    ComponentRepository,
    ProductRepository,
    WorkTypeRepository,
    WorkerRepository,
)
from app.schemas.master_data import (
    ComponentCreate,
    ComponentUpdate,
    ProductCreate,
    ProductSizeCreate,
    ProductSizeUpdate,
    ProductUpdate,
    WorkTypeCreate,
    WorkTypeUpdate,
    WorkerCreate,
    WorkerUpdate,
)


def next_code(repo, prefix: str) -> str:
    """The first free code, such as W-012."""
    number = repo.count() + 1
    while repo.get_by_code(f"{prefix}-{number:03d}"):
        number += 1
    return f"{prefix}-{number:03d}"


def require_free_name(repo, name: Optional[str], is_active: Optional[bool], item=None) -> None:
    """Two items in use may not share a name. One that is switched off does not count."""
    if item:
        renamed = name is not None and name.lower() != item.name.lower()
        switched_on = bool(is_active) and not item.is_active
        if not renamed and not switched_on:
            return
        name = name or item.name
        is_active = item.is_active if is_active is None else is_active
    if is_active and repo.name_in_use(name, item.id if item else None):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This name is already used.")


class ProductService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ProductRepository(db)

    def create_product(self, data: ProductCreate) -> Product:
        require_free_name(self.repo, data.name, data.is_active)
        existing = data.code and self.repo.get_by_code(data.code)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product with code '{data.code}' already exists."
            )
        product = Product(
            code=data.code or next_code(self.repo, "P"),
            name=data.name,
            description=data.description,
            is_active=data.is_active
        )
        created = self.repo.create(product)
        if data.initial_sizes:
            for size_name in dict.fromkeys(name.strip() for name in data.initial_sizes):
                if size_name:
                    self.repo.add_size(created.id, size_name)
        return self.repo.get_with_sizes(created.id)

    def get_product(self, product_id: uuid.UUID) -> Product:
        product = self.repo.get_with_sizes(product_id)
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found."
            )
        return product

    def list_products(self, skip: int = 0, limit: int = 100, active_only: bool = False) -> List[Product]:
        return self.repo.get_all_with_sizes(skip=skip, limit=limit, active_only=active_only)

    def update_product(self, product_id: uuid.UUID, data: ProductUpdate) -> Product:
        product = self.get_product(product_id)
        require_free_name(self.repo, data.name, data.is_active, product)
        if data.code and data.code.strip() != product.code:
            existing = self.repo.get_by_code(data.code)
            if existing and existing.id != product_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Product with code '{data.code}' already exists."
                )
        update_data = data.model_dump(exclude_unset=True)
        self.repo.update(product, update_data)
        return self.get_product(product_id)

    def add_size(self, product_id: uuid.UUID, data: ProductSizeCreate) -> ProductSize:
        self.get_product(product_id)  # Validate product exists
        size_name_clean = data.size_name.strip()
        existing_size = self.repo.get_size_by_name(product_id, size_name_clean)
        if existing_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Size '{size_name_clean}' already exists for this product."
            )
        return self.repo.add_size(product_id, size_name_clean, data.is_active, data.piece_weight_grams)

    def update_size(self, product_id: uuid.UUID, size_id: uuid.UUID, data: ProductSizeUpdate) -> ProductSize:
        size = self.repo.get_size_by_id(size_id)
        if not size or size.product_id != product_id:
            raise HTTPException(status_code=404, detail="Product size not found.")
        if data.size_name is not None:
            size_name = data.size_name.strip()
            existing = self.repo.get_size_by_name(product_id, size_name)
            if existing and existing.id != size_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Size '{size_name}' already exists for this product."
                )
            size.size_name = size_name
        if data.is_active is not None:
            size.is_active = data.is_active
        if "piece_weight_grams" in data.model_fields_set:  # an explicit null clears it
            size.piece_weight_grams = data.piece_weight_grams
        self.db.commit()
        self.db.refresh(size)
        return size

    def get_sizes(self, product_id: uuid.UUID) -> List[ProductSize]:
        self.get_product(product_id)
        return self.repo.get_sizes_for_product(product_id)


class ComponentService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ComponentRepository(db)

    def create_component(self, data: ComponentCreate) -> Component:
        require_free_name(self.repo, data.name, data.is_active)
        existing = data.code and self.repo.get_by_code(data.code)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Component with code '{data.code}' already exists."
            )
        component = Component(
            code=data.code or next_code(self.repo, "M"),
            name=data.name,
            description=data.description,
            default_unit=data.default_unit.strip().upper(),
            is_active=data.is_active
        )
        return self.repo.create(component)

    def get_component(self, component_id: uuid.UUID) -> Component:
        comp = self.repo.get(component_id)
        if not comp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Component not found."
            )
        return comp

    def list_components(self, skip: int = 0, limit: int = 100, active_only: bool = False) -> List[Component]:
        return self.repo.get_all(skip=skip, limit=limit, active_only=active_only)

    def update_component(self, component_id: uuid.UUID, data: ComponentUpdate) -> Component:
        comp = self.get_component(component_id)
        require_free_name(self.repo, data.name, data.is_active, comp)
        if data.default_unit and data.default_unit.strip().upper() != comp.default_unit:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A material's unit cannot be changed. Switch it off and add a new one."
            )
        if data.code and data.code.strip() != comp.code:
            existing = self.repo.get_by_code(data.code)
            if existing and existing.id != component_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Component with code '{data.code}' already exists."
                )
        update_data = data.model_dump(exclude_unset=True, exclude={"default_unit"})
        return self.repo.update(comp, update_data)


class WorkerService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = WorkerRepository(db)

    def create_worker(self, data: WorkerCreate) -> Worker:
        existing = data.worker_code and self.repo.get_by_code(data.worker_code)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Worker with code '{data.worker_code}' already exists."
            )
        worker = Worker(
            worker_code=data.worker_code or next_code(self.repo, "W"),
            name=data.name,
            phone=data.phone.strip() if data.phone else None,
            status=data.status,
            joining_date=data.joining_date,
            notes=data.notes
        )
        return self.repo.create(worker)

    def get_worker(self, worker_id: uuid.UUID) -> Worker:
        worker = self.repo.get(worker_id)
        if not worker:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Worker not found."
            )
        return worker

    def list_workers(self, skip: int = 0, limit: int = 100, status: Optional[WorkerStatus] = None) -> List[Worker]:
        return self.repo.get_all(skip=skip, limit=limit, status=status)

    def update_worker(self, worker_id: uuid.UUID, data: WorkerUpdate) -> Worker:
        worker = self.get_worker(worker_id)
        if data.worker_code and data.worker_code.strip() != worker.worker_code:
            existing = self.repo.get_by_code(data.worker_code)
            if existing and existing.id != worker_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Worker with code '{data.worker_code}' already exists."
                )
        update_data = data.model_dump(exclude_unset=True)
        return self.repo.update(worker, update_data)


class WorkTypeService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = WorkTypeRepository(db)

    def create_work_type(self, data: WorkTypeCreate) -> WorkType:
        require_free_name(self.repo, data.name, data.is_active)
        existing = data.code and self.repo.get_by_code(data.code)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Work type with code '{data.code}' already exists."
            )
        work_type = WorkType(
            code=data.code or next_code(self.repo, "K"),
            name=data.name,
            description=data.description,
            is_active=data.is_active
        )
        return self.repo.create(work_type)

    def get_work_type(self, work_type_id: uuid.UUID) -> WorkType:
        wt = self.repo.get(work_type_id)
        if not wt:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Work type not found."
            )
        return wt

    def list_work_types(self, skip: int = 0, limit: int = 100, active_only: bool = False) -> List[WorkType]:
        return self.repo.get_all(skip=skip, limit=limit, active_only=active_only)

    def update_work_type(self, work_type_id: uuid.UUID, data: WorkTypeUpdate) -> WorkType:
        wt = self.get_work_type(work_type_id)
        require_free_name(self.repo, data.name, data.is_active, wt)
        if data.code and data.code.strip() != wt.code:
            existing = self.repo.get_by_code(data.code)
            if existing and existing.id != work_type_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Work type with code '{data.code}' already exists."
                )
        update_data = data.model_dump(exclude_unset=True)
        return self.repo.update(wt, update_data)
