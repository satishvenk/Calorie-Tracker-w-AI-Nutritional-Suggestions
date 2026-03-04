# Phase 1 Implementation Summary

This document details all changes made to implement Phase 1 (Foundation) of the Calorie Tracker application.

---

## Overview

Phase 1 establishes the backend foundation: FastAPI setup, PostgreSQL database with async SQLAlchemy, Alembic migrations, USDA food search integration, meal CRUD operations, ingredient logging with nutrition snapshots, and daily nutrition summaries.

**Milestone achieved:** You can log a meal with ingredients and see your daily macros.

---

## Files Created

### 1. Dependencies (`backend/requirements.txt`)

```
fastapi>=0.109.0
uvicorn[standard]>=0.27.0
sqlalchemy[asyncio]>=2.0.25
asyncpg>=0.29.0
alembic>=1.13.1
pydantic-settings>=2.1.0
python-dotenv>=1.0.0
httpx>=0.26.0
python-dateutil>=2.8.2
```

**Purpose:** Defines all Python dependencies for Phase 1.

| Package | Purpose |
|---------|---------|
| `fastapi` | Web framework for building the API |
| `uvicorn` | ASGI server to run FastAPI |
| `sqlalchemy[asyncio]` | Async ORM for database operations |
| `asyncpg` | PostgreSQL async driver |
| `alembic` | Database migration tool |
| `pydantic-settings` | Configuration management via environment variables |
| `python-dotenv` | Load `.env` files |
| `httpx` | Async HTTP client for external API calls (USDA) |

---

### 2. Configuration (`backend/app/config.py`)

```python
class Settings(BaseSettings):
    database_url: str
    usda_api_key: str
    anthropic_api_key: str
    barcode_provider: str = "open_food_facts"
    llm_provider: str = "claude"
    default_user_id: int = 1  # Stubbed auth
```

**Purpose:** Centralized configuration using pydantic-settings. Loads from `.env` file automatically.

**Key decisions:**
- `default_user_id = 1` implements the "design for multi-user, build for single-user" principle
- Provider selection via environment variables enables the adapter pattern

---

### 3. Database Setup (`backend/app/database.py`)

```python
engine = create_async_engine(settings.database_url, pool_pre_ping=True)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession)

class Base(DeclarativeBase):
    pass

async def get_db() -> AsyncSession:
    # Dependency injection for FastAPI routes
```

**Purpose:** Async SQLAlchemy engine and session factory. The `get_db` function is a FastAPI dependency that provides database sessions to route handlers.

**Key decisions:**
- Full async throughout (as specified in architecture)
- `expire_on_commit=False` prevents lazy loading issues with async
- `pool_pre_ping=True` handles stale connections gracefully

---

### 4. ORM Models (`backend/app/models/`)

#### `user.py` - User Model
```python
class User(Base):
    id: int (primary key)
    created_at: datetime
    # Relationships: profile, meals
```

Stub user table. No authentication yet, but `user_id` column exists on all tables for future migration.

#### `user_profile.py` - User Profile Model
```python
class UserProfile(Base):
    id: int
    user_id: int (FK -> users)
    daily_calorie_goal: int
    protein_goal_g, carb_goal_g, fat_goal_g: Decimal
    dietary_preferences: list[str]  # PostgreSQL ARRAY
    disliked_foods: list[str]
    health_goals: str
```

Stores nutrition goals and preferences. Used by AI in Phase 3 for personalized suggestions.

#### `food_item.py` - Food Item Model
```python
class FoodItem(Base):
    id: int
    external_id: str      # USDA fdcId or barcode
    source: str           # 'usda' | 'open_food_facts' | 'nutritionix'
    name: str
    brand: str | None
    barcode: str | None
    serving_size_g: Decimal

    # Macros per 100g
    calories_per_100g, protein_per_100g, carbs_per_100g, fat_per_100g
    fiber_per_100g, sugar_per_100g

    # Micros per 100g
    sodium_mg, potassium_mg, calcium_mg, iron_mg, magnesium_mg, zinc_mg
    vitamin_c_mg, vitamin_d_ug, vitamin_b12_ug, folate_ug
```

Canonical food items cached from external API lookups. Prevents redundant API calls.

#### `meal.py` - Meal Model
```python
class Meal(Base):
    id: int
    user_id: int (FK -> users)
    name: str             # e.g., "Breakfast", "Post-workout"
    logged_at: datetime
    notes: str
    # Relationship: ingredients (cascade delete)
```

A meal is a named collection of ingredients at a point in time.

#### `meal_ingredient.py` - Meal Ingredient Model
```python
class MealIngredient(Base):
    id: int
    meal_id: int (FK -> meals, CASCADE DELETE)
    food_item_id: int (FK -> food_items)
    amount_g: Decimal

    # STORED AT LOG TIME (not calculated on read):
    calories, protein_g, carbs_g, fat_g, fiber_g
    sodium_mg, vitamin_c_mg, vitamin_d_ug, iron_mg
    calcium_mg, magnesium_mg, vitamin_b12_ug, folate_ug
```

**Critical architecture decision:** Nutrition values are calculated and stored when the ingredient is logged. This ensures:
- Historical logs remain accurate even if food data is corrected later
- Aggregation queries are fast (no joins/calculations needed)
- Trends are reliable over time

---

### 5. Pydantic Schemas (`backend/app/schemas/`)

#### `food.py`
| Schema | Purpose |
|--------|---------|
| `FoodItemBase` | Base fields for food items |
| `FoodItemCreate` | Creating new food items (includes external_id, source) |
| `FoodItemResponse` | API response for food items |
| `FoodSearchResult` | Single result from USDA search |
| `FoodSearchResponse` | List of search results with total count |

#### `meal.py`
| Schema | Purpose |
|--------|---------|
| `IngredientNutrition` | Calculated nutrition values |
| `MealIngredientCreate` | Adding ingredient to meal (food_item_id + amount_g) |
| `MealIngredientResponse` | Full ingredient with nutrition |
| `MealCreate` | Creating a new meal |
| `MealUpdate` | Updating meal name/notes |
| `MealResponse` | Full meal with ingredients |
| `MealSummary` | Meal overview with totals |

#### `nutrition.py`
| Schema | Purpose |
|--------|---------|
| `DailyNutritionSummary` | Aggregated nutrition for one day |
| `NutritionRangeSummary` | Averaged nutrition over date range |

#### `user.py`
| Schema | Purpose |
|--------|---------|
| `UserProfileBase` | Base profile fields |
| `UserProfileUpdate` | Updating profile |
| `UserProfileResponse` | API response for profile |

---

### 6. USDA Provider (`backend/app/providers/food_search/`)

#### `base.py` - Abstract Base Class
```python
class FoodSearchProvider(ABC):
    @abstractmethod
    async def search(query: str, page_size: int) -> list[FoodSearchResult]

    @abstractmethod
    async def get_food_details(external_id: str) -> FoodItemCreate | None
```

Defines the interface all food search providers must implement. Enables swapping providers via config.

#### `usda.py` - USDA Implementation
```python
class USDAProvider(FoodSearchProvider):
    BASE_URL = "https://api.nal.usda.gov/fdc/v1"

    async def search(query, page_size=25):
        # POST /foods/search
        # Prefers Foundation and SR Legacy data types (whole foods)

    async def get_food_details(external_id):
        # GET /food/{fdcId}
        # Returns full nutrition data
```

**USDA Nutrient IDs mapped:**
| Nutrient | USDA ID |
|----------|---------|
| Energy (kcal) | 1008 |
| Protein | 1003 |
| Carbohydrate | 1005 |
| Fat | 1004 |
| Fiber | 1079 |
| Sugar | 2000 |
| Sodium | 1093 |
| Potassium | 1092 |
| Calcium | 1087 |
| Iron | 1089 |
| Magnesium | 1090 |
| Zinc | 1095 |
| Vitamin C | 1162 |
| Vitamin D | 1114 |
| Vitamin B12 | 1178 |
| Folate | 1177 |

---

### 7. Services (`backend/app/services/`)

#### `food_service.py`
```python
class FoodService:
    async def search(query, page_size) -> FoodSearchResponse
        # Delegates to USDA provider

    async def get_by_id(food_id) -> FoodItem | None
        # Get cached food item by internal ID

    async def get_or_fetch(external_id) -> FoodItem | None
        # Check cache first, fetch from USDA if missing, then cache
```

**Key feature:** `get_or_fetch` implements the caching strategy. Food items are fetched once from USDA and stored locally to avoid redundant API calls.

#### `meal_service.py`
```python
class MealService:
    async def create_meal(meal_data) -> Meal
    async def get_meal(meal_id) -> Meal | None
    async def get_meals_for_date(target_date) -> list[Meal]
    async def update_meal(meal_id, meal_data) -> Meal | None
    async def delete_meal(meal_id) -> bool

    async def add_ingredient(meal_id, ingredient_data, food_item) -> MealIngredient
        # CALCULATES AND STORES NUTRITION AT LOG TIME

    async def remove_ingredient(meal_id, ingredient_id) -> bool

    def _calculate_nutrition(food_item, amount_g) -> dict
        # multiplier = amount_g / 100
        # Returns dict of calculated values
```

**Critical method:** `_calculate_nutrition` computes nutrition based on amount and stores it immediately. This is the core of the "store at log time" architecture principle.

#### `nutrition_service.py`
```python
class NutritionService:
    async def get_daily_summary(target_date) -> DailyNutritionSummary
        # SUM of all nutrients for meals on that date

    async def get_range_summary(start_date, end_date) -> NutritionRangeSummary
        # AVERAGE per day over the range
```

Uses SQL aggregation functions (`SUM`, `COUNT DISTINCT`) for efficient queries. No application-level loops needed.

---

### 8. API Routers (`backend/app/routers/`)

#### `food_search.py`
| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/v1/food/search?q={query}` | GET | Search USDA by name |
| `/api/v1/food/{food_id}` | GET | Get cached food by internal ID |
| `/api/v1/food/external/{external_id}` | GET | Get or fetch food by USDA ID |

#### `meals.py`
| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/v1/meals` | POST | Create new meal |
| `/api/v1/meals?date={YYYY-MM-DD}` | GET | Get meals for a date |
| `/api/v1/meals/{id}` | GET | Get meal with ingredients |
| `/api/v1/meals/{id}` | PUT | Update meal name/notes |
| `/api/v1/meals/{id}` | DELETE | Delete meal |
| `/api/v1/meals/{id}/ingredients` | POST | Add ingredient to meal |
| `/api/v1/meals/{id}/ingredients/{id}` | DELETE | Remove ingredient |

#### `nutrition.py`
| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/v1/nutrition/summary?date={date}` | GET | Daily totals |
| `/api/v1/nutrition/summary?start={date}&end={date}` | GET | Range averages |

---

### 9. Alembic Setup (`backend/migrations/`)

#### `alembic.ini`
Configuration file pointing to `migrations/` directory.

#### `env.py`
Async-aware migration environment that:
- Loads database URL from settings
- Imports all models for autogenerate detection
- Runs migrations using async engine

#### `script.py.mako`
Template for generated migration files.

---

### 10. Application Entry Point (`backend/app/main.py`)

```python
app = FastAPI(
    title="Calorie Tracker API",
    description="Personal nutrition tracker with AI-powered meal suggestions",
    version="0.1.0",
)

app.include_router(food_search.router, prefix="/api/v1")
app.include_router(meals.router, prefix="/api/v1")
app.include_router(nutrition.router, prefix="/api/v1")

@app.get("/health")
async def health_check():
    return {"status": "healthy"}
```

All routers mounted under `/api/v1` prefix as specified in architecture.

---

## Architecture Principles Applied

| Principle | Implementation |
|-----------|----------------|
| Deterministic systems for deterministic tasks | USDA API for food lookup, not Claude |
| Adapter pattern for external providers | `FoodSearchProvider` ABC with `USDAProvider` implementation |
| Design for multi-user, build for single-user | All tables have `user_id`, hardcoded to 1 in `config.py` |
| Thin routers | Routers only validate input and call services |
| Business logic in services | All CRUD and calculations in service layer |
| Nutrition stored at log time | `MealIngredient` stores calculated values, not references |
| Async throughout | All DB calls use async SQLAlchemy sessions |
| API keys server-side only | USDA key in backend `.env`, never exposed to client |

---

## Directory Structure Created

```
backend/
├── alembic.ini
├── requirements.txt
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── user_profile.py
│   │   ├── food_item.py
│   │   ├── meal.py
│   │   └── meal_ingredient.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── food.py
│   │   ├── meal.py
│   │   ├── nutrition.py
│   │   └── user.py
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── food_search.py
│   │   ├── meals.py
│   │   └── nutrition.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── food_service.py
│   │   ├── meal_service.py
│   │   └── nutrition_service.py
│   └── providers/
│       ├── __init__.py
│       ├── barcode/
│       │   └── __init__.py
│       ├── food_search/
│       │   ├── __init__.py
│       │   ├── base.py
│       │   └── usda.py
│       └── llm/
│           └── __init__.py
├── migrations/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
└── tests/
    └── __init__.py
```

---

## Next Steps (To Run the Server)

1. **Create virtual environment:**
   ```bash
   cd backend
   python3 -m venv venv
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env:
   # DATABASE_URL=postgresql+asyncpg://user:pass@localhost/calorie_tracker
   # USDA_API_KEY=your_key_here
   ```

4. **Create database:**
   ```sql
   CREATE DATABASE calorie_tracker;
   ```

5. **Run migrations:**
   ```bash
   alembic revision --autogenerate -m "Initial schema"
   alembic upgrade head
   ```

6. **Start server:**
   ```bash
   uvicorn app.main:app --reload
   ```

7. **Test endpoints:**
   - Health check: `GET http://localhost:8000/health`
   - API docs: `http://localhost:8000/docs`

---

## What's Next: Phase 2

Phase 2 (Barcode Scanning) will add:
- `BarcodeProvider` ABC in `providers/barcode/base.py`
- Open Food Facts implementation
- `GET /api/v1/food/barcode/{barcode}` endpoint
- iOS AVFoundation barcode scanner
