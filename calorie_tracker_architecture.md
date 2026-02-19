# Calorie Tracker w/ AI Nutritional Suggestions — Architecture Plan

## Project Overview

A personal iOS nutrition tracker with AI-powered meal suggestions and micronutrient gap analysis. Built for accuracy-first logging (exact ingredients and amounts), not estimation. Single user, personal use.

---

## Tech Stack

| Layer | Technology |
|---|---|
| iOS Client | Swift, SwiftUI |
| Barcode Scanning | AVFoundation (native iOS) |
| Backend | Python 3.12+, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy (async) |
| Migrations | Alembic |
| AI Provider | Anthropic Claude API (claude-sonnet-4-5) |
| Ingredient Database | USDA FoodData Central API (free) |
| Barcode Database | Open Food Facts API (free, swappable) |
| Config Management | python-dotenv / pydantic-settings |

---

## Guiding Architecture Principles

1. **Deterministic systems for deterministic tasks.** Claude is never used for food lookup or calorie calculation. Those are handled by APIs with real data. Claude is only used where reasoning over history is required.
2. **Adapter pattern for all external providers.** Barcode provider and LLM provider are both abstracted behind interfaces. Swapping Open Food Facts for Nutritionix, or Claude for GPT-4o, is a config change.
3. **Design for multi-user, build for single-user.** Every table has a `user_id` column. Auth middleware is stubbed but not enforced. Adding real auth later requires no schema changes.
4. **Thin iOS client.** Business logic, AI calls, and data transformation live on the backend. The iOS app is responsible for UI, camera access, and presenting data.
5. **API keys never touch the client.** All external API calls are proxied through the backend.

---

## Project Structure

```
nutritrack/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app entry point
│   │   ├── config.py                # Settings via pydantic-settings
│   │   ├── database.py              # Async SQLAlchemy engine + session
│   │   │
│   │   ├── models/                  # SQLAlchemy ORM models
│   │   │   ├── user.py
│   │   │   ├── meal.py
│   │   │   ├── meal_ingredient.py
│   │   │   ├── food_item.py
│   │   │   └── user_profile.py
│   │   │
│   │   ├── schemas/                 # Pydantic request/response schemas
│   │   │   ├── meal.py
│   │   │   ├── food.py
│   │   │   ├── nutrition.py
│   │   │   └── ai.py
│   │   │
│   │   ├── routers/                 # FastAPI route handlers
│   │   │   ├── meals.py
│   │   │   ├── food_search.py
│   │   │   ├── barcode.py
│   │   │   ├── nutrition.py
│   │   │   └── ai.py
│   │   │
│   │   ├── services/                # Business logic layer
│   │   │   ├── meal_service.py
│   │   │   ├── nutrition_service.py
│   │   │   └── ai_service.py
│   │   │
│   │   └── providers/               # Adapter pattern implementations
│   │       ├── base.py              # Abstract base classes
│   │       ├── barcode/
│   │       │   ├── base.py          # BarcodeProvider ABC
│   │       │   ├── open_food_facts.py
│   │       │   └── nutritionix.py   # Stubbed, ready to implement
│   │       ├── food_search/
│   │       │   ├── base.py          # FoodSearchProvider ABC
│   │       │   └── usda.py
│   │       └── llm/
│   │           ├── base.py          # LLMProvider ABC
│   │           └── claude.py
│   │
│   ├── migrations/                  # Alembic migration files
│   ├── tests/
│   ├── .env
│   ├── requirements.txt
│   └── alembic.ini
│
└── ios/
    └── NutriTrack/
        ├── Models/
        ├── Views/
        ├── ViewModels/
        └── Services/
            ├── APIClient.swift      # All backend calls
            └── BarcodeScanner.swift # AVFoundation wrapper
```

---

## Database Schema

```sql
-- Stub user table (no auth yet, user_id always = 1 in dev)
CREATE TABLE users (
    id            SERIAL PRIMARY KEY,
    created_at    TIMESTAMPTZ DEFAULT NOW()
);

-- User preferences and nutrition goals (onboarding data)
CREATE TABLE user_profiles (
    id                    SERIAL PRIMARY KEY,
    user_id               INTEGER REFERENCES users(id),
    daily_calorie_goal    INTEGER,
    protein_goal_g        DECIMAL(6,2),
    carb_goal_g           DECIMAL(6,2),
    fat_goal_g            DECIMAL(6,2),
    dietary_preferences   TEXT[],          -- e.g. ['vegetarian', 'gluten-free']
    disliked_foods        TEXT[],
    health_goals          TEXT,            -- free text, passed to Claude as context
    created_at            TIMESTAMPTZ DEFAULT NOW(),
    updated_at            TIMESTAMPTZ DEFAULT NOW()
);

-- Canonical food items (cached from USDA / Open Food Facts lookups)
-- Cache results so you're not hitting external APIs repeatedly
CREATE TABLE food_items (
    id                SERIAL PRIMARY KEY,
    external_id       VARCHAR(100),        -- USDA fdcId or OFF barcode
    source            VARCHAR(50),         -- 'usda' | 'open_food_facts' | 'nutritionix'
    name              VARCHAR(255) NOT NULL,
    brand             VARCHAR(255),        -- null for whole foods
    barcode           VARCHAR(50),
    serving_size_g    DECIMAL(8,2),
    calories_per_100g DECIMAL(8,2),
    protein_per_100g  DECIMAL(8,2),
    carbs_per_100g    DECIMAL(8,2),
    fat_per_100g      DECIMAL(8,2),
    fiber_per_100g    DECIMAL(8,2),
    sugar_per_100g    DECIMAL(8,2),
    -- Micronutrients (all per 100g)
    sodium_mg         DECIMAL(8,2),
    potassium_mg      DECIMAL(8,2),
    calcium_mg        DECIMAL(8,2),
    iron_mg           DECIMAL(8,2),
    magnesium_mg      DECIMAL(8,2),
    zinc_mg           DECIMAL(8,2),
    vitamin_c_mg      DECIMAL(8,2),
    vitamin_d_ug      DECIMAL(8,2),
    vitamin_b12_ug    DECIMAL(8,2),
    folate_ug         DECIMAL(8,2),
    created_at        TIMESTAMPTZ DEFAULT NOW()
);

-- A meal is a named collection of ingredients at a point in time
CREATE TABLE meals (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER REFERENCES users(id),
    name        VARCHAR(255),               -- e.g. "Breakfast", "Post-workout"
    logged_at   TIMESTAMPTZ DEFAULT NOW(),
    notes       TEXT
);

-- Each ingredient in a meal with exact amount
CREATE TABLE meal_ingredients (
    id              SERIAL PRIMARY KEY,
    meal_id         INTEGER REFERENCES meals(id) ON DELETE CASCADE,
    food_item_id    INTEGER REFERENCES food_items(id),
    amount_g        DECIMAL(8,2) NOT NULL,  -- always stored in grams
    -- Calculated nutrition for this ingredient at this amount
    -- Stored at log time so schema changes don't corrupt history
    calories        DECIMAL(8,2),
    protein_g       DECIMAL(8,2),
    carbs_g         DECIMAL(8,2),
    fat_g           DECIMAL(8,2),
    fiber_g         DECIMAL(8,2),
    sodium_mg       DECIMAL(8,2),
    vitamin_c_mg    DECIMAL(8,2),
    vitamin_d_ug    DECIMAL(8,2),
    iron_mg         DECIMAL(8,2),
    calcium_mg      DECIMAL(8,2),
    magnesium_mg    DECIMAL(8,2),
    vitamin_b12_ug  DECIMAL(8,2),
    folate_ug       DECIMAL(8,2)
);
```

**Key schema decision:** Nutrition values are calculated and stored on `meal_ingredients` at log time, not derived on read. This means historical logs are accurate even if food item data is later corrected, and aggregation queries are fast.

---

## API Surface

All endpoints prefixed `/api/v1/`.

### Food Search
```
GET  /food/search?q={query}          # Search USDA by name
GET  /food/barcode/{barcode}         # Lookup by barcode (via configured provider)
GET  /food/{id}                      # Get cached food item by internal ID
```

### Meals
```
POST   /meals                        # Create a new meal
GET    /meals?date={YYYY-MM-DD}      # Get all meals for a date
GET    /meals/{id}                   # Get meal with ingredients
PUT    /meals/{id}                   # Update meal name/notes
DELETE /meals/{id}                   # Delete meal
POST   /meals/{id}/ingredients       # Add ingredient to meal
DELETE /meals/{id}/ingredients/{id}  # Remove ingredient
```

### Nutrition
```
GET /nutrition/summary?date={date}               # Daily macro/calorie totals
GET /nutrition/summary?start={date}&end={date}   # Range summary
GET /nutrition/micronutrients?days={n}           # Avg micronutrient intake over n days
```

### AI
```
POST /ai/nutrient-gaps               # Analyze gaps vs goals over recent history
POST /ai/suggest-meals               # Get personalized meal suggestions
```

### User Profile
```
GET  /profile                        # Get user profile + goals
PUT  /profile                        # Update goals and preferences
```

---

## Adapter Pattern Implementation

### Barcode Provider

```python
# providers/barcode/base.py
from abc import ABC, abstractmethod
from app.schemas.food import FoodItem

class BarcodeProvider(ABC):
    @abstractmethod
    async def lookup(self, barcode: str) -> FoodItem | None:
        """Look up a food item by barcode. Returns None if not found."""
        ...

# providers/barcode/open_food_facts.py
class OpenFoodFactsProvider(BarcodeProvider):
    async def lookup(self, barcode: str) -> FoodItem | None:
        # Implementation here
        ...

# providers/barcode/nutritionix.py
class NutritionixProvider(BarcodeProvider):
    async def lookup(self, barcode: str) -> FoodItem | None:
        # Swap in when ready — same interface, different implementation
        ...
```

Configured via `.env`:
```
BARCODE_PROVIDER=open_food_facts   # or: nutritionix
```

### LLM Provider

```python
# providers/llm/base.py
from abc import ABC, abstractmethod

class LLMProvider(ABC):
    @abstractmethod
    async def complete(self, system: str, messages: list[dict]) -> str:
        ...

# providers/llm/claude.py
class ClaudeProvider(LLMProvider):
    async def complete(self, system: str, messages: list[dict]) -> str:
        # Anthropic SDK call here
        ...
```

---

## AI Integration Design

Claude is called in exactly two places. Both follow the same pattern: build a structured context object from the database, serialize it into the system prompt, ask a focused question.

### 1. Nutrient Gap Analysis

**When called:** User requests a weekly nutrition review.

**Context passed to Claude:**
- User's daily goals (calories, macros, micronutrient targets)
- Aggregated average intake over the past 7 days per nutrient
- User's dietary preferences and restrictions

**Prompt structure:**
```
System: You are a nutrition analyst. The user has provided their goals and
        their actual average intake over the past 7 days. Identify the 3-5
        most significant nutrient gaps. For each gap, state the nutrient,
        the shortfall, and 2-3 specific whole foods that would help address
        it. Be concise and practical. Do not suggest supplements unless the
        gap is very difficult to address through food.

User:   [Serialized JSON of goals vs. actuals]
```

**Response format:** Ask Claude to respond in JSON for reliable parsing:
```json
{
  "gaps": [
    {
      "nutrient": "Vitamin D",
      "goal_ug": 15,
      "actual_avg_ug": 3.2,
      "shortfall_pct": 79,
      "food_suggestions": ["salmon", "eggs", "fortified milk"]
    }
  ]
}
```

### 2. Personalized Meal Suggestions

**When called:** User requests meal ideas.

**Context passed to Claude:**
- User profile: goals, dietary preferences, disliked foods, health goals
- Top 20 most frequently logged foods (frequency signal = preference signal)
- Current day's logged meals (avoid suggesting what they've already eaten)
- Any active nutrient gaps from recent analysis

**Prompt structure:**
```
System: You are a personal nutrition coach. Based on the user's profile,
        eating history, and current nutrient gaps, suggest 3 meal ideas
        for [meal type]. Prioritize foods the user already eats and enjoys.
        Avoid anything in their disliked foods list. Each suggestion should
        meaningfully address at least one active nutrient gap if possible.
        Return JSON only.

User:   [Serialized context object]
```

**Response format:**
```json
{
  "suggestions": [
    {
      "name": "Salmon and roasted sweet potato",
      "addresses_gaps": ["Vitamin D", "Potassium"],
      "approximate_calories": 520,
      "ingredients": ["salmon fillet", "sweet potato", "olive oil", "spinach"],
      "reason": "You eat salmon regularly and are low on Vitamin D"
    }
  ]
}
```

**Important implementation note:** Claude does not calculate exact calories for suggestions. Suggestions are inspirational, not prescriptive. The user logs the actual meal with exact amounts, which triggers the real USDA lookup. This keeps the AI in its lane.

---

## Build Phases

### Phase 1 — Foundation (build this first, nothing else works without it)
- [ ] FastAPI project setup, PostgreSQL connection, Alembic migrations
- [ ] Run migrations, confirm schema in DB
- [ ] USDA food search endpoint (`GET /food/search`)
- [ ] Food item caching (don't re-fetch what's already in the DB)
- [ ] Meal CRUD endpoints
- [ ] Ingredient logging with calculated nutrition stored at log time
- [ ] Daily nutrition summary endpoint

**Milestone: You can log a meal with ingredients and see your daily macros.**

### Phase 2 — Barcode Scanning
- [ ] Open Food Facts provider implementation
- [ ] Nutritionix provider stub (same interface, not yet implemented)
- [ ] `GET /food/barcode/{barcode}` endpoint
- [ ] iOS: AVFoundation barcode scanner view
- [ ] iOS: connect scan result → backend lookup → add to meal

**Milestone: You can scan a product barcode and add it to a meal.**

### Phase 3 — AI Integration
- [ ] Claude provider implementation
- [ ] Micronutrient aggregation query (avg over N days vs. goals)
- [ ] `POST /ai/nutrient-gaps` endpoint
- [ ] `POST /ai/suggest-meals` endpoint with full context object
- [ ] iOS: nutrient gap summary screen
- [ ] iOS: meal suggestion screen

**Milestone: Claude analyzes your week and suggests meals based on your history.**

### Phase 4 — Polish + Future
- [ ] Nutritionix provider implementation (drop-in swap for barcode)
- [ ] User onboarding flow (goals + preferences → `user_profiles`)
- [ ] Meal history and trends views
- [ ] Add real auth (Supabase Auth or Clerk — no schema changes needed)
- [ ] Food data versioning + stale data notifications (see below)
- [ ] Phase 2 ML: on-device food classification model (future)

#### Phase 4 Detail: Food Data Versioning

Historical logs use snapshots (nutrition stored at log time), but USDA corrections represent genuinely more accurate data. Rather than silently mutating history or ignoring updates entirely, surface changes to the user.

**Schema additions:**
```sql
-- Add to food_items
last_verified_at    TIMESTAMPTZ    -- when data was last fetched from source

-- Add to meal_ingredients
food_data_version   TIMESTAMPTZ    -- snapshot of food_items.last_verified_at at log time
```

**Detection query:**
```sql
SELECT
    mi.*,
    mi.food_data_version < fi.last_verified_at AS data_has_updated
FROM meal_ingredients mi
JOIN food_items fi ON fi.id = mi.food_item_id
WHERE mi.meal_id = ?
```

**UX behaviour:** If `data_has_updated` is true, show a subtle indicator on the historical meal entry. Optionally show the user a delta (e.g. "protein for rolled oats has been updated from 13g to 15g per 100g since this was logged"). User can choose to recalculate the entry with current data or leave the snapshot intact.

---

## iOS Architecture Notes

Use MVVM. Each screen has a ViewModel that owns the network calls and state. Views are pure SwiftUI with no business logic.

```
Views/
  MealLogView.swift          # Log a meal, add ingredients
  FoodSearchView.swift       # Search + barcode scan
  DailySummaryView.swift     # Macros for today
  NutrientGapsView.swift     # AI gap analysis results
  MealSuggestionsView.swift  # AI suggestions

ViewModels/
  MealLogViewModel.swift
  FoodSearchViewModel.swift
  NutrientGapsViewModel.swift
  MealSuggestionsViewModel.swift

Services/
  APIClient.swift            # Single URLSession wrapper, all backend calls
  BarcodeScanner.swift       # AVFoundation camera session
```

`APIClient.swift` should point to `localhost:8000` in debug and a real server URL in release, controlled by a build configuration flag.

---

## Environment Variables

```bash
# backend/.env
DATABASE_URL=postgresql+asyncpg://user:password@localhost/nutritrack
ANTHROPIC_API_KEY=sk-ant-...
USDA_API_KEY=...                     # Free at https://fdc.nal.usda.gov/api-guide
BARCODE_PROVIDER=open_food_facts     # Switch to 'nutritionix' when ready
LLM_PROVIDER=claude                  # Future-proofed
NUTRITIONIX_APP_ID=...               # Leave blank until needed
NUTRITIONIX_API_KEY=...              # Leave blank until needed
```

---

## Key Design Decisions Log

| Decision | Rationale |
|---|---|
| Nutrition stored at log time on meal_ingredients | Keeps history consistent and trends reliable. Tradeoff: USDA corrections don't retroactively update logs. Mitigated in Phase 4 via data versioning — user is notified if source data has changed and can choose to recalculate. |
| Claude excluded from food logging | Deterministic lookup is more accurate and cheaper than LLM estimation |
| Adapter pattern for barcode + LLM providers | Provider swap is a config change, not a code change |
| user_id on all tables despite single-user | Auth can be added later with no schema migration |
| USDA for ingredients, Open Food Facts for barcodes | USDA has better whole food data; OFF has better branded/packaged product coverage |
| Suggestions are inspirational, not prescriptive | Claude doesn't calculate exact nutrition; user logs actual amounts via USDA |
