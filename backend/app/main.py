from fastapi import FastAPI

from app.routers import daily_log, food_search, nutrition, saved_meals

app = FastAPI(
    title="Calorie Tracker API",
    description="Personal nutrition tracker with AI-powered meal suggestions",
    version="0.1.0",
)

# Include routers with /api/v1 prefix
app.include_router(food_search.router, prefix="/api/v1")
app.include_router(daily_log.router, prefix="/api/v1")
app.include_router(saved_meals.router, prefix="/api/v1")
app.include_router(nutrition.router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
