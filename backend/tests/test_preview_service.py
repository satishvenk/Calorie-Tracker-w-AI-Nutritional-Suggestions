import asyncio
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select, text

from app.models import DailyLogIngredient, FoodPreview, MealType
from app.services import preview_service
from app.services.daily_log_service import DailyLogService
from app.services.food_service import FoodService
from app.services.preview_service import PreviewError, PreviewService

from tests.conftest import add_food

DAY = date(2026, 11, 17)


async def _create(service, *, conversation_id="c1", external_id="skyr1",
                  serving_type="grams", serving_count=100, replaces=None,
                  meal_type=MealType.snacks):
    return await service.create_preview(
        conversation_id=conversation_id,
        external_id=external_id,
        serving_type=serving_type,
        serving_count=serving_count,
        meal_type=meal_type,
        log_date=DAY,
        replaces_preview_id=replaces,
    )


@pytest.fixture
async def skyr(db, fake_provider):
    return await add_food(
        db, external_id="skyr1", name="Skyr", calories=60,
        portions=[("1 cup", 245), ("1 tbsp", 15)],
    )


async def _status(db, preview_id):
    # Select the column itself so we always read the database's current
    # value, never a stale object from the session's identity map.
    return (
        await db.execute(select(FoodPreview.status).where(FoodPreview.id == preview_id))
    ).scalar_one()


async def _logged_count(db):
    return (await db.execute(select(func.count()).select_from(DailyLogIngredient))).scalar_one()


# ---------------------------- creating --------------------------------
async def test_grams_and_portion_conversion(db, skyr):
    service = PreviewService(db)
    preview, _ = await _create(service, serving_type="Grams", serving_count=200)
    assert preview.amount_g == Decimal("200.00") and preview.portion_label is None

    preview, _ = await _create(service, serving_type="cup", serving_count=2)
    assert preview.amount_g == Decimal("490.00")  # 2 x 245g, prefix match on "1 cup"
    assert preview.portion_label == "1 cup" and preview.portion_quantity == Decimal("2")

    preview, _ = await _create(service, serving_type="tbsp", serving_count=3)
    assert preview.amount_g == Decimal("45.00")


async def test_unknown_portion_error_lists_available_portions(db, skyr):
    with pytest.raises(PreviewError) as err:
        await _create(PreviewService(db), serving_type="bowl")
    assert "1 cup" in err.value.message and "grams" in err.value.message


async def test_food_without_calories_or_not_found_cannot_be_previewed(db, fake_provider):
    await add_food(db, external_id="mystery", name="Mystery", calories=None)
    with pytest.raises(PreviewError):
        await _create(PreviewService(db), external_id="mystery")
    with pytest.raises(PreviewError):
        await _create(PreviewService(db), external_id="does-not-exist")


@pytest.mark.parametrize("count", [0, -5, 5001])
async def test_amount_limits(db, skyr, count):
    with pytest.raises(PreviewError):
        await _create(PreviewService(db), serving_count=count)


async def test_nothing_is_written_to_the_log_when_a_preview_is_created(db, skyr):
    await _create(PreviewService(db))
    assert await _logged_count(db) == 0


# ---------------------------- superseding -----------------------------
async def test_replacing_a_preview_supersedes_only_that_one(db, skyr):
    service = PreviewService(db)
    burrito, _ = await _create(service, serving_count=100)
    old_skyr, _ = await _create(service, serving_count=100)
    new_skyr, _ = await _create(service, serving_count=200, replaces=old_skyr.id)

    assert await _status(db, old_skyr.id) == "superseded"
    assert await _status(db, burrito.id) == "pending"
    assert await _status(db, new_skyr.id) == "pending"


@pytest.mark.parametrize("scenario", ["missing", "other_conversation", "not_pending"])
async def test_invalid_replaces_id_gives_one_generic_error_and_changes_nothing(db, skyr, scenario):
    service = PreviewService(db)
    target, _ = await _create(service, conversation_id="c2" if scenario == "other_conversation" else "c1")
    if scenario == "not_pending":
        await service.reject(target.id)
    replaces = "no-such-id" if scenario == "missing" else target.id
    before = await _status(db, target.id)

    with pytest.raises(PreviewError) as err:
        await _create(service, replaces=replaces)
    assert err.value.message == "That preview can't be replaced."
    assert await _status(db, target.id) == before


async def test_failed_create_does_not_supersede_the_old_preview(db, skyr):
    service = PreviewService(db)
    old, _ = await _create(service)
    with pytest.raises(PreviewError):
        await _create(service, external_id="does-not-exist", replaces=old.id)
    assert await _status(db, old.id) == "pending"


# ---------------------------- approving -------------------------------
async def test_approve_writes_one_log_entry_with_recomputed_snapshot(db, skyr):
    service = PreviewService(db)
    preview, _ = await _create(service, serving_type="cup", serving_count=2)
    outcome = await service.approve(preview.id)

    assert outcome.already_completed is False
    assert await _status(db, preview.id) == "completed"
    rows = (await db.execute(select(DailyLogIngredient))).scalars().all()
    assert len(rows) == 1
    assert rows[0].amount_g == Decimal("490.00")
    assert rows[0].calories == Decimal("294.00")  # 60 kcal/100g * 4.9
    assert rows[0].portion_label == "1 cup"


async def test_completed_preview_points_at_the_log_row_it_created(db, skyr):
    service = PreviewService(db)
    preview, _ = await _create(service)
    await service.approve(preview.id)

    link = (
        await db.execute(select(FoodPreview.logged_ingredient_id).where(FoodPreview.id == preview.id))
    ).scalar_one()
    logged_id = (await db.execute(select(DailyLogIngredient.id))).scalar_one()
    assert link == logged_id


async def test_deleting_the_logged_entry_clears_the_link_instead_of_failing(db, skyr):
    service = PreviewService(db)
    preview, _ = await _create(service)
    await service.approve(preview.id)
    logged_id = (await db.execute(select(DailyLogIngredient.id))).scalar_one()

    await DailyLogService(db).delete_ingredient(logged_id)  # user deletes it in the diary

    link = (
        await db.execute(select(FoodPreview.logged_ingredient_id).where(FoodPreview.id == preview.id))
    ).scalar_one()
    assert link is None
    assert await _status(db, preview.id) == "completed"


async def test_previews_that_are_not_completed_have_no_link(db, skyr):
    service = PreviewService(db)
    preview, _ = await _create(service)
    link = (
        await db.execute(select(FoodPreview.logged_ingredient_id).where(FoodPreview.id == preview.id))
    ).scalar_one()
    assert link is None


async def test_second_approve_is_a_no_op(db, skyr):
    service = PreviewService(db)
    preview, _ = await _create(service)
    await service.approve(preview.id)
    again = await service.approve(preview.id)
    assert again.already_completed is True
    assert await _logged_count(db) == 1


async def test_concurrent_approves_log_exactly_once(db, session_factory, skyr):
    preview, _ = await _create(PreviewService(db))

    async def approve():
        async with session_factory() as session:
            return await PreviewService(session).approve(preview.id)

    outcomes = await asyncio.gather(approve(), approve(), approve())
    assert sum(1 for o in outcomes if not o.already_completed) == 1
    assert await _logged_count(db) == 1


@pytest.mark.parametrize("final_state", ["superseded", "rejected"])
async def test_dead_previews_cannot_be_approved(db, skyr, final_state):
    service = PreviewService(db)
    preview, _ = await _create(service)
    if final_state == "rejected":
        await service.reject(preview.id)
    else:
        await _create(service, replaces=preview.id)
    with pytest.raises(PreviewError):
        await service.approve(preview.id)
    assert await _logged_count(db) == 0


async def test_stale_pending_preview_expires_instead_of_logging(db, skyr):
    service = PreviewService(db)
    preview, _ = await _create(service)
    old = (preview_service.PREVIEW_TTL + timedelta(minutes=1)).total_seconds()
    await db.execute(
        text("UPDATE food_previews SET created_at = now() - make_interval(secs => :s) WHERE id = :id"),
        {"s": old, "id": preview.id},
    )
    await db.commit()
    with pytest.raises(PreviewError):
        await service.approve(preview.id)
    assert await _status(db, preview.id) == "expired"
    assert await _logged_count(db) == 0


async def test_failed_write_leaves_preview_approved_and_retry_succeeds(db, skyr, monkeypatch):
    service = PreviewService(db)
    preview, _ = await _create(service)

    real = DailyLogService.add_ingredient_rows
    calls = {"n": 0}

    async def flaky(self, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("database hiccup")
        return await real(self, *args, **kwargs)

    monkeypatch.setattr(DailyLogService, "add_ingredient_rows", flaky)

    with pytest.raises(RuntimeError):
        await service.approve(preview.id)
    assert await _status(db, preview.id) == "approved"
    assert await _logged_count(db) == 0

    await service.approve(preview.id)  # the card's Retry button
    assert await _status(db, preview.id) == "completed"
    assert await _logged_count(db) == 1


# ---------------------------- rejecting -------------------------------
async def test_reject_is_idempotent_and_only_from_pending(db, skyr):
    service = PreviewService(db)
    preview, _ = await _create(service)
    await service.reject(preview.id)
    await service.reject(preview.id)
    assert await _status(db, preview.id) == "rejected"

    other, _ = await _create(service)
    await service.approve(other.id)
    with pytest.raises(PreviewError):
        await service.reject(other.id)
