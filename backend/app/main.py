from fastapi import FastAPI
from sqlalchemy import select

from app.database import async_session_factory
from app.models.user import User
from app.models.user_profile import UserProfile
from app.routers import ai, daily_log, food_search, nutrition, saved_meals
from app.services import rdi_cache

app = FastAPI(
    title="Calorie Tracker API",
    description="Personal nutrition tracker with AI-powered meal suggestions",
    version="0.1.0",
)


@app.on_event("startup")
async def warm_rdi_cache():
    async with async_session_factory() as session:
        await rdi_cache.warm_cache(session)


@app.on_event("startup")
async def seed_default_user():
    async with async_session_factory() as session:
        result = await session.execute(select(User).where(User.id == 1))
        if not result.scalar_one_or_none():
            session.add(User(id=1))
            await session.commit()

        profile_result = await session.execute(
            select(UserProfile).where(UserProfile.user_id == 1)
        )
        profile = profile_result.scalar_one_or_none()
        if profile is None:
            session.add(
                UserProfile(
                    user_id=1,
                    age=27,
                    biological_sex_for_recommendations="male",
                )
            )
            await session.commit()
        else:
            updated = False
            if profile.age is None:
                profile.age = 27
                updated = True
            if profile.biological_sex_for_recommendations is None:
                profile.biological_sex_for_recommendations = "male"
                updated = True
            if updated:
                await session.commit()

# Include routers with /api/v1 prefix
app.include_router(food_search.router, prefix="/api/v1")
app.include_router(daily_log.router, prefix="/api/v1")
app.include_router(saved_meals.router, prefix="/api/v1")
app.include_router(nutrition.router, prefix="/api/v1")
app.include_router(ai.router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
