from decimal import Decimal

from sqlalchemy import ForeignKey, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class MealIngredient(Base):
    __tablename__ = "meal_ingredients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    meal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("meals.id", ondelete="CASCADE"), nullable=False
    )
    food_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("food_items.id"), nullable=False
    )

    # Amount in grams
    amount_g: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)

    # Calculated nutrition for this ingredient at this amount
    # Stored at log time so history remains accurate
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
    meal: Mapped["Meal"] = relationship(back_populates="ingredients")
    food_item: Mapped["FoodItem"] = relationship()


from app.models.meal import Meal  # noqa: E402, F401
from app.models.food_item import FoodItem  # noqa: E402, F401
