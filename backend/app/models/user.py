from datetime import datetime

from sqlalchemy import DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    profile: Mapped["UserProfile"] = relationship(back_populates="user", uselist=False)
    meals: Mapped[list["Meal"]] = relationship(back_populates="user")


# Avoid circular imports
from app.models.user_profile import UserProfile  # noqa: E402, F401
from app.models.meal import Meal  # noqa: E402, F401
