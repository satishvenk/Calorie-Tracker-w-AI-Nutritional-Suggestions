from datetime import datetime
from decimal import Decimal

from sqlalchemy import ARRAY, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database import Base


class UserProfile(Base):
    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint("age IS NULL OR age >= 19", name="ck_user_profile_age_adult"),
        CheckConstraint(
            "biological_sex_for_recommendations IS NULL "
            "OR biological_sex_for_recommendations IN "
            "('male', 'female', 'prefer_not_to_say')",
            name="ck_user_profile_bio_sex",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)

    # Demographics — used only for NIH-based RDI lookup
    age: Mapped[int | None] = mapped_column(Integer)
    biological_sex_for_recommendations: Mapped[str | None] = mapped_column(String(20))

    # Nutrition goals
    daily_calorie_goal: Mapped[int | None] = mapped_column(Integer)
    protein_goal_g: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    carb_goal_g: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    fat_goal_g: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))

    # Preferences
    dietary_preferences: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    disliked_foods: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    health_goals: Mapped[str | None] = mapped_column(Text)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="profile")


from app.models.user import User  # noqa: E402, F401
