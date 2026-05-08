from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class RDI(Base):
    """Reference Daily Intake (NIH) for a (bracket, sex, nutrient) tuple.

    Values are seeded from NIH RDA / Tolerable Upper Intake Level tables
    (https://ods.od.nih.gov). The table is small, static, and read-heavy —
    cached in memory at app startup by the recommendation service.
    """

    __tablename__ = "rdi"
    __table_args__ = (
        UniqueConstraint(
            "bracket_id",
            "biological_sex_for_recommendations",
            "nutrient",
            name="uq_rdi_bracket_sex_nutrient",
        ),
        CheckConstraint(
            "biological_sex_for_recommendations IN ('male', 'female', 'prefer_not_to_say')",
            name="ck_rdi_bio_sex",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    bracket_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("age_bracket.id"), nullable=False, index=True
    )
    biological_sex_for_recommendations: Mapped[str] = mapped_column(
        String(20), nullable=False
    )
    nutrient: Mapped[str] = mapped_column(String(50), nullable=False)
    recommended_value: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    unit: Mapped[str] = mapped_column(String(10), nullable=False)
    upper_limit: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
