from decimal import Decimal

from sqlalchemy import ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class FoodPortion(Base):
    """A single user-selectable portion for a food item.

    Populated alongside the nutrition write-through cache when a food is first
    fetched from a provider (USDA foodPortions, OFF serving_size). Powers the
    iOS portion picker so users can log "1 medium banana" instead of "118g".
    """

    __tablename__ = "food_portions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    food_item_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("food_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Display label shown in the picker, e.g. "1 medium (7\" to 7-7/8\" long)"
    # or "1 cup, sliced". Free-form text sourced from the provider.
    label: Mapped[str] = mapped_column(String(255), nullable=False)

    # Authoritative grams for this portion. amount_g for a logged ingredient
    # is computed as portion_quantity * gram_weight.
    gram_weight: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)

    # Stable display order within a food's portion list.
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Relationships
    food_item: Mapped["FoodItem"] = relationship(back_populates="portions")


from app.models.food_item import FoodItem  # noqa: E402, F401
