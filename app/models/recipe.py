import uuid
from decimal import Decimal
from sqlalchemy import CheckConstraint, ForeignKey, Numeric, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.master_data import Component


class RecipeItem(Base, TimestampMixin):
    """How many of a component go into one finished piece of a product size."""

    __tablename__ = "recipe_items"

    product_size_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("product_sizes.id", ondelete="CASCADE"),
        nullable=False
    )
    component_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("components.id"),
        nullable=False,
        index=True
    )
    quantity_per_piece: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)

    component: Mapped["Component"] = relationship("Component")

    __table_args__ = (
        UniqueConstraint("product_size_id", "component_id", name="uq_recipe_component"),
        CheckConstraint("quantity_per_piece > 0", name="chk_recipe_quantity_positive"),
    )
