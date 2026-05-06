from fastapi import FastAPI
from sqlalchemy import select

from app.database import async_session_factory
from app.models.user import User
from app.routers import daily_log, food_search, nutrition, saved_meals

app = FastAPI(
    title="Calorie Tracker API",
    description="Personal nutrition tracker with AI-powered meal suggestions",
    version="0.1.0",
)


@app.on_event("startup")
async def seed_default_user():
    async with async_session_factory() as session:
        result = await session.execute(select(User).where(User.id == 1))
        if not result.scalar_one_or_none():
            session.add(User(id=1))
            await session.commit()

# Include routers with /api/v1 prefix
app.include_router(food_search.router, prefix="/api/v1")
app.include_router(daily_log.router, prefix="/api/v1")
app.include_router(saved_meals.router, prefix="/api/v1")
app.include_router(nutrition.router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
