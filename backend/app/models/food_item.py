from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database import Base


class FoodItem(Base):
    __tablename__ = "food_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # External identifiers
    external_id: Mapped[str | None] = mapped_column(String(100))
    source: Mapped[str | None] = mapped_column(String(50))  # 'usda' | 'open_food_facts' | 'nutritionix'

    # Basic info
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    brand: Mapped[str | None] = mapped_column(String(255))
    barcode: Mapped[str | None] = mapped_column(String(50))

    # Serving info
    serving_size_g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))

    # Macronutrients per 100g
    calories_per_100g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    protein_per_100g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    carbs_per_100g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    fat_per_100g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    fiber_per_100g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    sugar_per_100g: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))

    # Micronutrients per 100g
    sodium_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    potassium_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    calcium_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    iron_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    magnesium_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    zinc_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    vitamin_c_mg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    vitamin_d_ug: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    vitamin_b12_ug: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    folate_ug: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    portions: Mapped[list["FoodPortion"]] = relationship(
        back_populates="food_item",
        cascade="all, delete-orphan",
        order_by="FoodPortion.sort_order",
    )


from app.models.food_portion import FoodPortion  # noqa: E402, F401
