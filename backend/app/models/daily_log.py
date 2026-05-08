from datetime import date as date_type
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database import Base
from app.models.meal_type import MealType, meal_type_enum


class DailyLogEntry(Base):
    """One meal-block (e.g. 2026-04-08 / lunch) for a user.

    A given (user, date, meal_type) has at most one entry — its ingredients
    list grows as the user logs more food into that block.
    """

    __tablename__ = "daily_log_entries"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "date", "meal_type", name="uq_daily_log_user_date_meal"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, index=True
    )
    date: Mapped[date_type] = mapped_column(Date, nullable=False, index=True)
    meal_type: Mapped[MealType] = mapped_column(meal_type_enum, nullable=False)

    # Day-level completion (set on the entry; rolling-average analysis only
    # considers days where the user explicitly marked logging as done).
    completed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    ingredients: Mapped[list["DailyLogIngredient"]] = relationship(
        back_populates="log_entry",
        cascade="all, delete-orphan",
    )


class DailyLogIngredient(Base):
    """A single logged ingredient inside a meal block.

    Nutrition is snapshotted at log time per Architecture Principle 6 —
    historical logs must remain immutable even if USDA data is later refreshed.
    """

    __tablename__ = "daily_log_ingredients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    log_entry_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("daily_log_entries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    food_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("food_items.id"), nullable=False
    )

    # Authoritative grams used for all nutrition math.
    amount_g: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)

    # Display fields for the portion picker (see SavedMealIngredient for shape).
    portion_label: Mapped[str | None] = mapped_column(String(255))
    portion_quantity: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))

    # Nutrition snapshot at log time — never recalculated.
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
    log_entry: Mapped["DailyLogEntry"] = relationship(back_populates="ingredients")
    food_item: Mapped["FoodItem"] = relationship()

    @property
    def food_name(self) -> str | None:
        return self.food_item.name if self.food_item else None


from app.models.food_item import FoodItem  # noqa: E402, F401
from app.models.user import User  # noqa: E402, F401
