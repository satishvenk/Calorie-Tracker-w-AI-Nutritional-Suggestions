from sqlalchemy import CheckConstraint, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AgeBracket(Base):
    """Adult NIH age brackets used to look up RDI values.

    Static reference data — seeded via migration and never edited at runtime.
    Age 18 is treated as 19 (first adult bracket); enforced at the application
    layer during onboarding rather than via DB constraint.
    """

    __tablename__ = "age_bracket"
    __table_args__ = (
        CheckConstraint("min_age >= 19", name="ck_age_bracket_min_adult"),
        CheckConstraint("max_age > min_age", name="ck_age_bracket_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    min_age: Mapped[int] = mapped_column(Integer, nullable=False)
    max_age: Mapped[int] = mapped_column(Integer, nullable=False)
