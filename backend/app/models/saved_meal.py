from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database import Base


class SavedMeal(Base):
    """A user-defined reusable meal template.

    Ingredients are copied (not referenced) into a daily log entry at log
    time, so editing the template later does not mutate historical logs.
    """

    __tablename__ = "saved_meals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, index=True
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    ingredients: Mapped[list["SavedMealIngredient"]] = relationship(
        back_populates="saved_meal",
        cascade="all, delete-orphan",
    )


class SavedMealIngredient(Base):
    """An ingredient inside a saved meal template.

    Stores a nutrition snapshot at the moment the template was created/edited
    so the template's totals stay stable even if the underlying food_item is
    later refreshed from USDA.
    """

    __tablename__ = "saved_meal_ingredients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    saved_meal_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("saved_meals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    food_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("food_items.id"), nullable=False
    )

    # Authoritative grams used for all nutrition math.
    amount_g: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)

    # Display fields for the portion picker. Both nullable: when the user
    # entered grams directly, both are null and the UI renders "{amount_g}g".
    portion_label: Mapped[str | None] = mapped_column(String(255))
    portion_quantity: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))

    # Nutrition snapshot at the time the ingredient was added to the template.
    calories: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    protein_g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    carbs_g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    fat_g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    fiber_g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    sodium_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    potassium_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    vitamin_c_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    vitamin_d_ug: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    iron_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    calcium_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    magnesium_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    vitamin_b12_ug: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    folate_ug: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))

    # Relationships
    saved_meal: Mapped["SavedMeal"] = relationship(back_populates="ingredients")
    food_item: Mapped["FoodItem"] = relationship()

    @property
    def food_name(self) -> str | None:
        return self.food_item.name if self.food_item else None


from app.models.food_item import FoodItem  # noqa: E402, F401
from app.models.user import User  # noqa: E402, F401
