from datetime import date as date_type
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.database import Base
from app.models.meal_type import MealType, meal_type_enum

# Lifecycle (see DECISIONS.md D3):
#   pending -> approved -> completed
#   pending -> rejected | superseded | expired
PREVIEW_STATUSES = (
    "pending",
    "approved",
    "completed",
    "rejected",
    "superseded",
    "expired",
)


class FoodPreview(Base):
    """A single-item "this is what would be logged" preview shown on a card.

    Created by the agent's log_food_preview tool. Nothing is written to the
    daily log until the user approves the preview from the app (the approve
    endpoint is the only writer; the model has no write tool).

    The id is an opaque uuid string minted by us, not the model API's
    tool_use id, so storage isn't tied to a provider's id format.
    """

    __tablename__ = "food_previews"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','approved','completed','rejected','superseded','expired')",
            name="ck_food_previews_status",
        ),
        Index("ix_food_previews_conversation_status", "conversation_id", "status"),
        # Unique: a card has at most one successor, so chains are straight
        # lines (DECISIONS.md D6 amendment). NULLs don't collide.
        Index("uq_food_previews_replaces_preview_id", "replaces_preview_id", unique=True),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, index=True
    )
    # Not a foreign key yet: the conversation history table (D5) doesn't
    # exist. Previews are scoped to a conversation by this id.
    conversation_id: Mapped[str] = mapped_column(String(64), nullable=False)

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="pending"
    )

    food_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("food_items.id"), nullable=False
    )
    meal_type: Mapped[MealType] = mapped_column(meal_type_enum, nullable=False)
    log_date: Mapped[date_type] = mapped_column(Date, nullable=False)

    # Authoritative grams; portion fields are display-only, same shape as
    # DailyLogIngredient so approval can pass them straight through.
    amount_g: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    portion_label: Mapped[str | None] = mapped_column(String(255))
    portion_quantity: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))

    # Set when the preview completes: the log row this approval created, so a
    # future edit tool can go from a card to its entry. SET NULL because the
    # user can delete the logged entry from the diary afterwards.
    logged_ingredient_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("daily_log_ingredients.id", ondelete="SET NULL")
    )

    # The card this one replaced (set on the NEW card). Lets get_preview walk
    # from a superseded card to the newest one. SET NULL so a deleted old
    # card can't block anything.
    replaces_preview_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("food_previews.id", name="fk_food_previews_replaces_preview_id", ondelete="SET NULL"),
    )

    # What the card showed (computed in code, display only). The logged
    # snapshot is recomputed from the food at approval time.
    nutrition: Mapped[dict] = mapped_column(JSONB, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
