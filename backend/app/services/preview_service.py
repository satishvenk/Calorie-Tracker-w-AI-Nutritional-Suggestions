"""Preview lifecycle for the agent's confirm-before-write flow.

Design is recorded in DECISIONS.md (D2, D3, D6):
- The model can only create previews. Writing to the daily log happens in
  approve(), called from an app button, never from a model tool.
- A new preview supersedes only the preview it replaces, and the supersede
  and the insert happen in one transaction.
- approve() locks the preview row, so the first request wins and a double
  tap or retry cannot log twice. If the write fails the preview stays
  `approved` so Retry works.
"""
import re
import uuid
from dataclasses import dataclass
from datetime import date as date_type
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import FoodItem, FoodPreview, MealType
from app.schemas.agent import FoodPreviewBlock, FoodPreviewData, PreviewPortion
from app.schemas.daily_log import DailyLogIngredientCreate, DailyLogResponse
from app.services.daily_log_service import DailyLogService
from app.services.food_service import FoodService
from app.services.nutrition_snapshot import compute_snapshot

# A pending preview older than this is treated as expired when touched.
PREVIEW_TTL = timedelta(minutes=30)
# There is deliberately no policy limit on how much of a food can be logged
# (the user sees the card and must tap Confirm). The only limit is physical:
# the largest value a Numeric(8, 2) column holds. It applies to the amount,
# the portion quantity and every nutrition snapshot field. A bigger value
# would fail at insert, and for the log row that happens after the user has
# approved, leaving the card stuck on Retry. So we check here, up front.
COLUMN_MAX = Decimal("999999.99")

# A card can be replaced while pending, or approved (the write failed and the
# card is showing Retry). Anything else is final. See DECISIONS.md D6.
REPLACEABLE_STATUSES = ("pending", "approved")
# get_preview follows replaced-by links at most this many hops.
MAX_CHAIN_HOPS = 10

_GRAM_WORDS = {"g", "gram", "grams"}
_MAX_LISTED_PORTIONS = 8


class PreviewError(Exception):
    """An expected failure with a message that is safe to show the model
    and the user. Anything else is a bug and is not wrapped."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


@dataclass
class ApprovalOutcome:
    preview: FoodPreview
    day: DailyLogResponse | None
    already_completed: bool = False


@dataclass
class PreviewView:
    preview: FoodPreview
    food: FoodItem
    # The status to show: a stale pending card reads as expired.
    status: str


@dataclass
class PreviewLookup:
    own: PreviewView
    # Only set when `own` is superseded and the chain leads to a live card.
    newest: PreviewView | None = None


class PreviewService:
    def __init__(self, db: AsyncSession, food_service: FoodService | None = None):
        self.db = db
        self.user_id = settings.default_user_id
        self.food_service = food_service or FoodService(db)

    # ------------------------------------------------------------------
    # Create (called by the model's log_food_preview tool)
    # ------------------------------------------------------------------
    async def create_preview(
        self,
        *,
        conversation_id: str,
        external_id: str,
        serving_type: str,
        serving_count: float,
        meal_type: MealType,
        log_date: date_type,
        replaces_preview_id: str | None = None,
    ) -> tuple[FoodPreview, FoodItem]:
        food = await self.food_service.get_or_fetch(external_id)
        if food is None:
            raise PreviewError(
                "Could not find that food. Search again and use an external_id "
                "from the results."
            )
        if food.calories_per_100g is None:
            raise PreviewError("That food has no calorie data, so it can't be logged.")

        amount_g, portion_label, portion_quantity = _resolve_amount(
            food, serving_type, serving_count
        )
        snapshot = compute_snapshot(food, amount_g)
        _ensure_snapshot_fits(snapshot)
        nutrition = {k: (float(v) if v is not None else None) for k, v in snapshot.items()}

        # Supersede the replaced preview and insert the new one together.
        if replaces_preview_id is not None:
            replaced = await self._lock_preview(replaces_preview_id, conversation_id)
            # The row lock above makes this status check final: if an approve
            # request was writing this card, we waited for it and now see
            # `completed`, so it can't be replaced (D6 amendment).
            if replaced is None or replaced.status not in REPLACEABLE_STATUSES:
                # One generic message for "missing", "not yours" and "not
                # replaceable" so ids can't be probed.
                # Nothing changed: commit just releases the row lock.
                await self.db.commit()
                raise PreviewError("That preview can't be replaced.")
            replaced.status = "superseded"

        preview = FoodPreview(
            id=str(uuid.uuid4()),
            user_id=self.user_id,
            conversation_id=conversation_id,
            status="pending",
            replaces_preview_id=replaces_preview_id,
            food_item_id=food.id,
            meal_type=meal_type,
            log_date=log_date,
            amount_g=amount_g,
            portion_label=portion_label,
            portion_quantity=portion_quantity,
            nutrition=nutrition,
        )
        self.db.add(preview)
        await self.db.commit()
        return preview, food

    # ------------------------------------------------------------------
    # Read (called by the model's get_preview tool)
    # ------------------------------------------------------------------
    async def get_preview(self, preview_id: str, conversation_id: str) -> "PreviewLookup":
        """Read a card's current state, scoped to this user and conversation.

        If the card was superseded, also follow the replaced-by links to the
        newest card in its chain, so the model has both: the card's own
        (frozen) values and the card now on screen. No locks: read only.
        """
        own = await self._get_scoped(preview_id, conversation_id)
        if own is None:
            # Same message for "missing" and "not yours" so ids can't be probed.
            raise PreviewError("That preview doesn't exist.")

        newest: PreviewView | None = None
        if own.status == "superseded":
            current = own
            for _ in range(MAX_CHAIN_HOPS):
                successor = await self._get_successor(current.id, conversation_id)
                if successor is None:
                    break
                current = successor
                if current.status != "superseded":
                    break
            if current is not own and current.status != "superseded":
                newest = await self._view(current)
        return PreviewLookup(own=await self._view(own), newest=newest)

    async def _get_scoped(self, preview_id: str, conversation_id: str) -> FoodPreview | None:
        stmt = select(FoodPreview).where(
            FoodPreview.id == preview_id,
            FoodPreview.user_id == self.user_id,
            FoodPreview.conversation_id == conversation_id,
        )
        # populate_existing: always the row's current state, never a copy
        # this session loaded earlier (the tool promises no stale reads).
        stmt = stmt.execution_options(populate_existing=True)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def _get_successor(self, preview_id: str, conversation_id: str) -> FoodPreview | None:
        stmt = select(FoodPreview).where(
            FoodPreview.replaces_preview_id == preview_id,
            FoodPreview.user_id == self.user_id,
            FoodPreview.conversation_id == conversation_id,
        )
        stmt = stmt.execution_options(populate_existing=True)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def _view(self, preview: FoodPreview) -> "PreviewView":
        food = await self.db.get(FoodItem, preview.food_item_id)
        # A pending card older than the TTL is expired, whether or not
        # anything has touched it yet.
        status = "expired" if preview.status == "pending" and _is_stale(preview) else preview.status
        return PreviewView(preview=preview, food=food, status=status)

    # ------------------------------------------------------------------
    # Approve / reject (called by app endpoints, never by the model)
    # ------------------------------------------------------------------
    async def approve(self, preview_id: str) -> ApprovalOutcome:
        preview = await self._lock_preview(preview_id)
        if preview is None:
            raise PreviewError("Preview not found.")

        if preview.status == "completed":
            # Double tap or retry after success: nothing more to do. commit()
            # (with nothing changed) just releases the row lock without
            # expiring the loaded object the way rollback() would.
            await self.db.commit()
            return ApprovalOutcome(preview, day=None, already_completed=True)

        if preview.status == "pending" and _is_stale(preview):
            preview.status = "expired"
            await self.db.commit()
            raise PreviewError("This preview expired. Ask for it again.")

        if preview.status not in ("pending", "approved"):
            await self.db.commit()
            raise PreviewError(f"This preview is {preview.status} and can't be approved.")

        preview.status = "approved"
        item = DailyLogIngredientCreate(
            food_item_id=preview.food_item_id,
            amount_g=float(preview.amount_g),
            portion_label=preview.portion_label,
            portion_quantity=(
                float(preview.portion_quantity)
                if preview.portion_quantity is not None
                else None
            ),
        )
        try:
            # Savepoint: if the write fails we roll back only the write and
            # still persist `approved`, so the card's Retry button works.
            async with self.db.begin_nested():
                logs = DailyLogService(self.db)
                rows = await logs.add_ingredient_rows(
                    preview.log_date, preview.meal_type, [item], commit=False
                )
                day = await logs.get_day(preview.log_date)
        except Exception:
            await self.db.commit()
            raise

        preview.status = "completed"
        preview.logged_ingredient_id = rows[0].id
        await self.db.commit()
        return ApprovalOutcome(preview, day=day)

    async def reject(self, preview_id: str) -> FoodPreview:
        preview = await self._lock_preview(preview_id)
        if preview is None:
            raise PreviewError("Preview not found.")
        if preview.status == "rejected":
            await self.db.commit()
            return preview
        if preview.status != "pending":
            await self.db.commit()
            raise PreviewError(f"This preview is {preview.status} and can't be rejected.")
        preview.status = "rejected"
        await self.db.commit()
        return preview

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    async def _lock_preview(
        self, preview_id: str, conversation_id: str | None = None
    ) -> FoodPreview | None:
        """Fetch a preview for this user with a row lock, optionally
        scoped to a conversation. The database row is the source of truth."""
        # populate_existing: after taking the lock we must see the row's
        # current state, not a copy this session loaded earlier.
        stmt = (
            select(FoodPreview)
            .where(FoodPreview.id == preview_id, FoodPreview.user_id == self.user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if conversation_id is not None:
            stmt = stmt.where(FoodPreview.conversation_id == conversation_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()


# Provider text shown on a card is clipped to the same length the model sees
# in tool results (DECISIONS.md D9). The stored food keeps the full text.
MAX_BRAND_CHARS = 60


def clip_text(text: str | None, limit: int) -> str | None:
    if text is None:
        return None
    return text if len(text) <= limit else text[: limit - 1] + "…"


def build_preview_block(preview: FoodPreview, food: FoodItem) -> FoodPreviewBlock:
    """Build the card data for the app from a stored preview and its food."""
    return FoodPreviewBlock(
        data=FoodPreviewData(
            preview_id=preview.id,
            status=preview.status,
            food_name=food.name,
            brand=clip_text(food.brand, MAX_BRAND_CHARS),
            amount_g=float(preview.amount_g),
            portion_label=preview.portion_label,
            portion_quantity=(
                float(preview.portion_quantity)
                if preview.portion_quantity is not None
                else None
            ),
            meal_type=preview.meal_type.value,
            date=preview.log_date.isoformat(),
            nutrition=preview.nutrition,
            portions=[
                PreviewPortion(label=p.label, gram_weight=float(p.gram_weight))
                for p in food.portions
            ],
        )
    )


def _is_stale(preview: FoodPreview) -> bool:
    return datetime.now(timezone.utc) - preview.created_at > PREVIEW_TTL


def _resolve_amount(
    food: FoodItem, serving_type: str, serving_count: float
) -> tuple[Decimal, str | None, Decimal | None]:
    """Convert (serving_type, serving_count) to grams.

    Grams always work. Anything else must match one of the food's portion
    labels; the count is the number of that portion (same meaning as the
    iOS portion picker: gram_weight * quantity). No match is an error that
    lists the valid options so the model can choose again or ask the user.
    """
    try:
        count = Decimal(str(serving_count))
    except Exception:
        raise PreviewError("serving_count must be a number.")
    if not count.is_finite():
        raise PreviewError("serving_count must be a number.")
    if count <= 0:
        raise PreviewError("serving_count must be greater than zero.")

    wanted = serving_type.strip().lower()
    if wanted in _GRAM_WORDS:
        amount_g, label, quantity = count, None, None
    else:
        portion = _match_portion(food, wanted)
        if portion is None:
            options = [_clip(p.label, 60) for p in food.portions[:_MAX_LISTED_PORTIONS]]
            hint = f" Available portions: {options}." if options else " This food has no portions."
            raise PreviewError(
                f"No portion matching '{_clip(serving_type, 40)}'.{hint} Use one of "
                "those, or use grams."
            )
        amount_g = Decimal(portion.gram_weight) * count
        label, quantity = portion.label, count

    # Check before quantize(): quantizing an absurdly large Decimal raises.
    if amount_g > COLUMN_MAX or (quantity is not None and quantity > COLUMN_MAX):
        raise PreviewError("That amount is too large to log.")
    amount_g = amount_g.quantize(Decimal("0.01"))
    if amount_g <= 0:
        raise PreviewError("That amount is too small to log.")
    return amount_g, label, quantity


def _ensure_snapshot_fits(snapshot: dict[str, Decimal | None]) -> None:
    """Refuse an amount whose scaled nutrition would not fit the log row's
    columns (a high-sodium food in large quantity, say). Same limit as the
    amount: the storage ceiling, not a policy."""
    for field, value in snapshot.items():
        if value is not None and abs(value) > COLUMN_MAX:
            raise PreviewError(
                f"That amount is too large to log ({field} would exceed the storage limit)."
            )


def _match_portion(food: FoodItem, wanted: str):
    """Exact match on the label, then on the label with its leading number
    removed ("1 tbsp" -> "tbsp"), then a prefix match ("cup" -> "cup, sliced").
    First match by sort_order wins."""
    for p in food.portions:
        if p.label.strip().lower() == wanted:
            return p
    for p in food.portions:
        if _strip_leading_number(p.label) == wanted:
            return p
    for p in food.portions:
        if _strip_leading_number(p.label).startswith(wanted):
            return p
    return None


def _strip_leading_number(label: str) -> str:
    return re.sub(r"^[\d./\s]+", "", label.strip().lower())


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"
