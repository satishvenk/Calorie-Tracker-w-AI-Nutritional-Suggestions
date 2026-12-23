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
| Ingredient Database | USDA + Nutritionix (multi-source via `FOOD_SEARCH_PROVIDERS`) |
| Barcode Database | Nutritionix primary; Open Food Facts retained as fallback option |
| Config Management | python-dotenv / pydantic-settings |

---

## Guiding Architecture Principles

1. **Deterministic systems for deterministic tasks.** Claude is never used for food lookup or calorie calculation. Those are handled by APIs with real data. Claude is only used where reasoning over history is required.
2. **Adapter pattern for all external providers.** Barcode, food-search, and LLM providers are abstracted behind interfaces. Switching from Open Food Facts to Nutritionix for barcodes, or from Claude to GPT-4o, is a config change. Multi-source providers (e.g. USDA + Nutritionix fanned out in parallel) compose by wrapping single-source providers — same interface, just a different implementation.
3. **Design for multi-user, build for single-user.** Every table has a `user_id` column. Auth middleware is stubbed but not enforced. Adding real auth later requires no schema changes.
4. **Thin iOS client.** Business logic, AI calls, and data transformation live on the backend. The iOS app is responsible for UI, camera access, and presenting data.
5. **API keys never touch the client.** All external API calls are proxied through the backend.
6. **Saved meal ingredients are copied on log, never referenced.** When a user logs from a saved meal, ingredients are copied into the log entry at that point in time. Editing a saved meal later does not affect historical log entries.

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
│   │   │   ├── daily_log_entry.py
│   │   │   ├── daily_log_ingredient.py
│   │   │   ├── saved_meal.py
│   │   │   ├── saved_meal_ingredient.py
│   │   │   ├── food_item.py
│   │   │   └── user_profile.py
│   │   │
│   │   ├── schemas/                 # Pydantic request/response schemas
│   │   │   ├── log.py
│   │   │   ├── saved_meal.py
│   │   │   ├── food.py
│   │   │   ├── nutrition.py
│   │   │   └── ai.py
│   │   │
│   │   ├── routers/                 # FastAPI route handlers
│   │   │   ├── log.py
│   │   │   ├── saved_meals.py
│   │   │   ├── food_search.py
│   │   │   ├── barcode.py
│   │   │   ├── nutrition.py
│   │   │   └── ai.py
│   │   │
│   │   ├── services/                # Business logic layer
│   │   │   ├── log_service.py
│   │   │   ├── saved_meal_service.py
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
        │   ├── DiaryView.swift           # Day view with four meal type blocks
        │   ├── FoodSearchView.swift      # Search + barcode scan
        │   ├── SavedMealsView.swift      # Browse + create saved meals
        │   ├── NutrientGapsView.swift    # AI gap analysis results
        │   └── MealSuggestionsView.swift # AI suggestions
        ├── ViewModels/
        │   ├── DiaryViewModel.swift
        │   ├── FoodSearchViewModel.swift
        │   ├── SavedMealsViewModel.swift
        │   ├── NutrientGapsViewModel.swift
        │   └── MealSuggestionsViewModel.swift
        └── Services/
            ├── APIClient.swift           # All backend calls
            └── BarcodeScanner.swift      # AVFoundation wrapper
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
CREATE TABLE food_items (
    id                SERIAL PRIMARY KEY,
    external_id       VARCHAR(100),        -- USDA fdcId or OFF barcode
    source            VARCHAR(50),         -- 'usda' | 'open_food_facts' | 'nutritionix'
    name              VARCHAR(255) NOT NULL,
    brand             VARCHAR(255),
    barcode           VARCHAR(50),
    serving_size_g    DECIMAL(8,2),
    calories_per_100g DECIMAL(8,2),
    protein_per_100g  DECIMAL(8,2),
    carbs_per_100g    DECIMAL(8,2),
    fat_per_100g      DECIMAL(8,2),
    fiber_per_100g    DECIMAL(8,2),
    sugar_per_100g    DECIMAL(8,2),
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

-- Meal type enum — four fixed types, matches the diary UI blocks
CREATE TYPE meal_type AS ENUM ('breakfast', 'lunch', 'dinner', 'snacks');

-- A diary log entry: one meal block for a given day
-- e.g. user_id=1, date=2026-04-07, meal_type='lunch'
CREATE TABLE daily_log_entries (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER REFERENCES users(id),
    date        DATE NOT NULL,
    meal_type   meal_type NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- Ingredients within a daily log entry, with nutrition snapshot at log time
CREATE TABLE daily_log_ingredients (
    id              SERIAL PRIMARY KEY,
    log_entry_id    INTEGER REFERENCES daily_log_entries(id) ON DELETE CASCADE,
    food_item_id    INTEGER REFERENCES food_items(id),
    amount_g        DECIMAL(8,2) NOT NULL,
    -- Nutrition snapshot — stored at log time, never recalculated on read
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

-- User-defined reusable meal templates (e.g. "Yogurt Bowl", "Post-workout shake")
-- No date or meal_type — these are templates, not log entries
CREATE TABLE saved_meals (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER REFERENCES users(id),
    name        VARCHAR(255) NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

-- Ingredients belonging to a saved meal template
CREATE TABLE saved_meal_ingredients (
    id              SERIAL PRIMARY KEY,
    saved_meal_id   INTEGER REFERENCES saved_meals(id) ON DELETE CASCADE,
    food_item_id    INTEGER REFERENCES food_items(id),
    amount_g        DECIMAL(8,2) NOT NULL
    -- No nutrition snapshot here — calculated at log time when copied to daily_log_ingredients
);
```

**Key schema decisions:**
- `meal_type` is a Postgres enum, not a lookup table. The four types are fixed and will not change. A lookup table would add unnecessary complexity for a static set.
- Nutrition values are calculated and stored on `daily_log_ingredients` at log time, not derived on read. Historical logs are accurate even if food item data is later corrected.
- `saved_meals` are templates only — no date, no meal_type. When a user logs from a saved meal, ingredients are **copied** into a new `daily_log_entry` at that moment. Editing the saved meal later does not affect historical entries.

---

## API Surface

All endpoints prefixed `/api/v1/`.

### Food Search
```
GET  /food/search?q={query}          # Search USDA by name
GET  /food/barcode/{barcode}         # Lookup by barcode (via configured provider)
GET  /food/{id}                      # Get cached food item by internal ID
```

### Daily Log (Diary)
```
GET    /log/{date}                                      # Full day view, grouped by meal_type
POST   /log/{date}/{meal_type}/ingredients              # Add ingredient to a meal block
DELETE /log/entries/{entry_id}                          # Remove a log entry
POST   /log/{date}/{meal_type}/from-saved-meal/{id}    # Copy saved meal into a log entry
```

### Saved Meals
```
GET    /saved-meals                  # List user's saved meals
POST   /saved-meals                  # Create a saved meal
PUT    /saved-meals/{id}             # Update a saved meal
DELETE /saved-meals/{id}             # Delete a saved meal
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
```

Configured via `.env`:
```
BARCODE_PROVIDER=open_food_facts   # or: nutritionix
```

### Food Search Provider

```python
# providers/food_search/base.py
class FoodSearchProvider(ABC):
    source: str = ""  # set by each concrete provider — used as cache row source

    @abstractmethod
    async def search(self, query: str, page_size: int = 25) -> list[FoodSearchResult]: ...

    @abstractmethod
    async def get_food_details(self, external_id: str) -> FoodItemCreate | None: ...

    def cache_key_for(self, external_id: str) -> tuple[str, str]:
        """Default: pass-through. Multi-source overrides to unwrap routing prefixes."""
        return (external_id, self.source)
```

Configured via `.env`:
```
FOOD_SEARCH_PROVIDERS=usda                 # single provider
FOOD_SEARCH_PROVIDERS=usda,nutritionix     # multi-source: parallel fan-out, interleaved results
```

Multi-source is itself a `FoodSearchProvider` — `MultiSourceFoodSearchProvider(providers=[...])`. It rewrites each child's `external_id` with a `<source>::<raw_id>` routing prefix so `get_food_details` can dispatch back to the right child later. `cache_key_for` unwraps the prefix so cache rows are stored under the child's raw `(external_id, source)` and shared with single-source lookups.

### LLM Provider

```python
# providers/llm/base.py
from abc import ABC, abstractmethod

class LLMProvider(ABC):
    @abstractmethod
    async def complete(self, system: str, messages: list[dict]) -> str:
        ...
```

---

## AI Integration Design

Claude is called in exactly two places. Both follow the same pattern: build a structured context object from the database, serialize it into the system prompt, ask a focused question.

### 1. Nutrient Gap Analysis

**Context passed to Claude:**
- User's daily goals (calories, macros, micronutrient targets)
- Aggregated average intake over the past 7 days per nutrient
- User's dietary preferences and restrictions

**Response format:**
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

**Context passed to Claude:**
- User profile: goals, dietary preferences, disliked foods, health goals
- Top 20 most frequently logged foods
- Current day's logged meals
- Active nutrient gaps from recent analysis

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

Claude does not calculate exact calories for suggestions. Suggestions are inspirational — the user logs the actual meal with exact amounts via USDA lookup.

---

## Build Phases

### Phase 1 — Foundation ✅
FastAPI setup, DB + migrations, USDA food search, meal CRUD, ingredient logging with nutrition snapshot, daily summary endpoint.

### Phase 2 — Barcode Scanning ✅
Open Food Facts provider, barcode endpoint, iOS AVFoundation scanner.

### Phase 3 — UI/UX ✅
**Do schema changes first. Do not build iOS UI until migrations are run and endpoints are updated.**

**Schema migration:**
- Add `meal_type` Postgres enum
- Create `daily_log_entries`, `daily_log_ingredients`, `saved_meals`, `saved_meal_ingredients`
- Drop `meals` table — review the generated migration manually before running to confirm no unintended cascades

**Backend:**
- [ ] `GET /log/{date}` — full day view grouped by meal_type
- [ ] `POST /log/{date}/{meal_type}/ingredients` — add ingredient to meal block
- [ ] `DELETE /log/entries/{entry_id}`
- [ ] `POST /log/{date}/{meal_type}/from-saved-meal/{id}` — copy ingredients at log time
- [ ] `GET/POST/PUT/DELETE /saved-meals`

**iOS:**
- [ ] Diary day view with Breakfast / Lunch / Dinner / Snacks blocks
- [ ] Date navigator (arrows or swipe)
- [ ] Per-block nutrition totals + daily summary
- [ ] Empty state per block: "Nothing logged yet — tap to add"
- [ ] First-use empty state: "Log your first meal to get started — the more you track, the better your suggestions get"
- [ ] Saved meals library: browse, create, log from
- [ ] Food search UX: debounced input, recent/frequent items surfaced
- [ ] Error handling: USDA unavailable → banner with retry. Do not fall back to Open Food Facts for name search.
- [ ] Visual design pass: typography, spacing, color consistency

**Milestone: The app works as a usable food diary before any AI features are added.**

### Phase 4 — AI Integration ✅
- [ ] Claude provider implementation
- [ ] Micronutrient aggregation query (avg over N days vs. goals)
- [ ] `POST /ai/nutrient-gaps` endpoint
- [ ] `POST /ai/suggest-meals` endpoint with full context object
- [ ] iOS: nutrient gap summary screen
- [ ] iOS: meal suggestion screen

**Milestone: Claude analyzes your week and suggests meals based on your history.**

### Phase 4.5 — RAG Layer ✅
Do not start until Phase 4 AI endpoints are working and the eval framework (30 test cases) is in place.

- [x] Corpus: NIH micronutrient fact sheets, peer-reviewed reviews and meta-analyses (USDA Dietary Guidelines summary was trialled and dropped — contributed zero chunks across 145 retrieval opportunities; see eval writeup)
- [ ] Ingestion pipeline: LangChain loaders, RecursiveCharacterTextSplitter (chunk_size=800, overlap=100), OpenAI embeddings, Chroma/Pinecone
- [ ] Retrieval pipeline: similarity search + MMR reranking, top-K=5, async
- [ ] Integration: inject retrieved chunks into Claude system prompt as `NUTRITIONAL CONTEXT` block
- [ ] Fallback: if retrieval fails, fall back to non-RAG Claude call — never error the endpoint
- [ ] Evaluation: before/after comparison on 30 test cases, document retrieval precision + quality + latency

**Corpus inventory (assembled 2026-05-23)**

14 documents, ~59 MB on disk, 1138 chunks at chunk_size=800. Not committed to git; lives at `backend/app/providers/rag/corpus/`.

| Category | Subdir | Count |
|---|---|---|
| NIH ODS Health Professional fact sheets (D, B12, Iron, Calcium, Magnesium, Folate, Potassium, Vitamin C) | `ods-fact-sheets/` | 8 |
| Peer-reviewed reviews and meta-analyses | `papers/` | 6 |

Papers, each chosen for a distinct angle not covered by the NIH/USDA foundation:

- Christensen et al., *A Data Driven Approach to Identify Safe and Adequate Schemes for Vitamin D Fortification* (Foods, 2022) — food-engineering perspective on D fortification
- Punetha & O'Callaghan, *Micronutrients in Future Diets: Considerations for Dietary Iron and the Food Matrix Effects on Bioavailability* (Molecular Nutrition & Food Research, 2024) — iron bioavailability and food-matrix interactions
- *Plant-Based Diet and Risk of Iron-deficiency Anemia: A Review of the Current Evidence* (Current Nutrition Reports, 2025) — diet-pattern-specific iron risk
- Neufingerl & Eilander, *Nutrient Intake and Status in Adults Consuming Plant-Based Diets Compared to Meat-Eaters: A Systematic Review* (Nutrients, 2021) — multi-nutrient adult plant-based comparison
- *Modern vision of the Mediterranean diet* (Journal of Preventive Medicine and Hygiene, 2022) — Mediterranean diet composition and food groups
- Russell et al., *Micronutrient Deficiencies Associated with a Gluten-Free Diet in Patients with Celiac Disease and Non-Celiac Gluten or Wheat Sensitivity: A Systematic Review and Meta-Analysis* (J Clin Med, 2025) — GF-specific deficiency prevalence

### Phase 5 — Polish
- [x] Nutritionix provider — barcode (`9a1c066`) + food search (`64364e4`)
- [x] Multi-source food search — `e4b34f2` (USDA + Nutritionix fanned out in parallel; data completeness scoring still pending)
- [x] Local food_items cache search — `67898c1`
- [ ] User onboarding flow (goals + preferences → `user_profiles`)
- [ ] Meal history and trends views
- [ ] Add real auth (Supabase Auth or Clerk — no schema changes needed)
- [ ] Food data versioning + stale data notifications
- [ ] Data completeness scoring across multi-source results
- [ ] Rate limiting (slowapi) — token bucket vs sliding window trade-offs

---

## iOS Architecture Notes

Use MVVM. Each screen has a ViewModel that owns the network calls and state. Views are pure SwiftUI with no business logic.

`APIClient.swift` uses `BASE_URL` when the scheme sets it (NutriTrack-Local points at `localhost:8000`), then `API_HOST` from the git-ignored `Secrets.xcconfig`, then `localhost:8000`.

---

## Environment Variables

```bash
# backend/.env
APP_API_KEY=...            # shared key the iOS app sends in X-API-Key
DATABASE_URL=postgresql+asyncpg://user:password@localhost/calorie_tracker
ANTHROPIC_API_KEY=sk-ant-...
USDA_API_KEY=...
BARCODE_PROVIDER=open_food_facts
LLM_PROVIDER=claude
NUTRITIONIX_APP_ID=...
NUTRITIONIX_API_KEY=...
```

---

## Key Design Decisions Log

| Decision | Rationale |
|---|---|
| Nutrition stored at log time on daily_log_ingredients | Keeps history consistent and trends reliable. USDA corrections don't retroactively update logs — mitigated in Phase 5 via data versioning. |
| Claude excluded from food logging | Deterministic lookup is more accurate and cheaper than LLM estimation |
| Adapter pattern for barcode + LLM providers | Provider swap is a config change, not a code change |
| user_id on all tables despite single-user | Auth can be added later with no schema migration |
| Shared `X-API-Key` on every `/api/v1` route; `/health` open | Keeps strangers from running up provider bills or editing the log now that the URL is public. The backend refuses every request if `APP_API_KEY` is unset, so a missing variable never exposes the API. It proves the caller is our app, not who the user is: a key shipped in an app can be extracted, so real auth is still Phase 5. |
| USDA + Nutritionix for food search (multi-source); Nutritionix preferred for barcodes (OFF retained as fallback) | USDA-only search was too literal — whole-word matching meant "Skyr" returned nothing unless spelled "Icelandic Provisions Skyr." Nutritionix's `/v2/search/instant` handles partial matches and common-food recognition USDA cannot. Multi-source fans both out in parallel so users get the best of each, with graceful degradation when one provider is down or rate-limited. OFF stays in the codebase as a `BARCODE_PROVIDER` option in case Nutritionix terms change. The original "different data strengths — not interchangeable" framing held in theory but the UX cost of USDA's strict matching outweighed the data-purity argument. |
| Suggestions are inspirational, not prescriptive | Claude doesn't calculate exact nutrition; user logs actual amounts via USDA |
| saved_meals ingredients copied on log, not referenced | Editing a saved meal never corrupts historical log entries. Simpler than a Cronometer-style update propagation system. |
| meal_type is a Postgres enum, not a lookup table | Four fixed types that will not change. Enum is appropriate; a lookup table would add unnecessary complexity. |
| RAG implemented inside LLMProvider | Endpoint contracts unchanged. Router and service layers are unaware of RAG. |
| Corpus not committed to git | Large files tracked in this doc instead. |
| OpenAI text-embedding-3-small (not -large) | 1536-dim is sufficient at ~1K-chunk corpus size; 5× cheaper per token than -large; recall gap negligible at this scale. Full-corpus embedding cost is <$0.05. |
| RAG chunk_size=800 / overlap=100 | Holds roughly one substantial paragraph of source prose; 100-char overlap preserves cross-paragraph context for queries spanning section boundaries. LangChain RecursiveCharacterTextSplitter default region for technical prose. |
| Corpus skews to NIH ODS fact sheets over peer-reviewed papers | Fact sheets cover food sources and bioavailability for every tracked nutrient. Papers add depth only where the foundation is thin (diet-pattern context, comparative population data). Landed at 6 papers vs the spec's "5–10" — picked for distinct angles, not quantity. The USDA Dietary Guidelines summary PDF was trialled but contributed zero chunks during eval and was dropped from the corpus. |
| OpenAI for embeddings only | Claude remains the sole LLM for generation. |