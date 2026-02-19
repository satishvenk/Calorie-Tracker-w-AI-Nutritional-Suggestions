# Calorie Tracker w/ AI Nutritional Suggestions — Claude Code Context

## Project Overview

A personal iOS nutrition tracker with AI-powered meal suggestions and micronutrient gap analysis. Built for accuracy-first logging using exact ingredients and amounts. Single user, personal use.

## Repository Structure

```
Calorie-Tracker-w-AI-Nutritional-Suggestions/
├── CLAUDE.md
├── calorie_tracker_architecture.md     # Full architecture decisions and rationale
├── README.md
├── backend/                            # Python + FastAPI
└── ios/                                # Swift + SwiftUI
```

## Tech Stack

| Layer | Technology |
|---|---|
| iOS Client | Swift, SwiftUI |
| Barcode Scanning | AVFoundation (native iOS) |
| Backend | Python 3.12+, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy (async) |
| Migrations | Alembic |
| AI Provider | Anthropic Claude API (claude-sonnet-4-5-20250929) |
| Ingredient Database | USDA FoodData Central API |
| Barcode Database | Open Food Facts API (swappable via adapter pattern) |

## Architecture Principles

These are non-negotiable. Do not deviate from them without discussion.

1. **Deterministic systems for deterministic tasks.** Claude API is never used for food lookup or calorie calculation. Those use USDA/Open Food Facts. Claude is only used for nutrient gap analysis and meal suggestions.

2. **Adapter pattern for all external providers.** Barcode provider and LLM provider are both abstracted behind abstract base classes. Swapping providers is a config change, not a code change.

3. **Design for multi-user, build for single-user.** Every database table has a `user_id` column. Auth is stubbed (hardcoded `user_id = 1` in dev). Do not add real auth unless explicitly asked.

4. **Thin iOS client.** Business logic, AI calls, and data transformation live on the backend. The iOS app handles UI, camera, and data presentation only.

5. **API keys never touch the iOS client.** All external API calls are proxied through the backend.

6. **Nutrition values are stored at log time.** When an ingredient is added to a meal, calculate and store the nutrition values on the `meal_ingredients` row immediately. Do not calculate nutrition dynamically on read. Historical logs must be immutable.

## Project Structure (Backend)

```
backend/
├── app/
│   ├── main.py                  # FastAPI app entry point
│   ├── config.py                # Settings via pydantic-settings
│   ├── database.py              # Async SQLAlchemy engine + session
│   ├── models/                  # SQLAlchemy ORM models
│   ├── schemas/                 # Pydantic request/response schemas
│   ├── routers/                 # FastAPI route handlers (thin, no business logic)
│   ├── services/                # Business logic layer
│   └── providers/               # Adapter pattern implementations
│       ├── barcode/             # BarcodeProvider ABC + implementations
│       ├── food_search/         # FoodSearchProvider ABC + USDA implementation
│       └── llm/                 # LLMProvider ABC + Claude implementation
├── migrations/                  # Alembic migration files
├── tests/
├── .env                         # Never commit this
├── .env.example                 # Commit this — variable names without values
├── requirements.txt
└── alembic.ini
```

## Environment Variables

All required variables are documented in `backend/.env.example`. The active provider is controlled via:

```
BARCODE_PROVIDER=open_food_facts   # or: nutritionix
LLM_PROVIDER=claude                # future-proofed for swapping
```

## Database

PostgreSQL running locally via Postgres.app on default port 5432. Database name: `calorie_tracker`.

Migrations are managed by Alembic. Always generate a migration after changing a model:
```bash
alembic revision --autogenerate -m "description of change"
alembic upgrade head
```

Never modify the database schema directly. Always go through Alembic.

## API Conventions

- All endpoints prefixed with `/api/v1/`
- Routers are thin — they validate input and call services, nothing else
- Business logic lives in `services/`, never in routers
- All responses use Pydantic schemas defined in `schemas/`
- Use async throughout — all DB calls use async SQLAlchemy sessions

## AI Integration

Claude is called in exactly two places:

1. **`POST /api/v1/ai/nutrient-gaps`** — analyzes average intake over past N days vs. user goals, returns structured JSON identifying gaps and food suggestions
2. **`POST /api/v1/ai/suggest-meals`** — takes user profile, meal history, frequent foods, and active gaps as context, returns structured meal suggestions as JSON

Both endpoints must ask Claude to respond in JSON only. Parse the response with a try/except and handle malformed JSON gracefully.

Claude never calculates exact calories for suggestions. Suggestions are inspirational — the user logs the actual meal with exact amounts via USDA lookup.

## Build Phases

Work through these in order. Do not start Phase 2 until Phase 1 is complete.

- **Phase 1 — Foundation:** FastAPI setup, DB + migrations, USDA food search, meal CRUD, ingredient logging with nutrition snapshot, daily summary endpoint
- **Phase 2 — Barcode Scanning:** Open Food Facts provider, barcode endpoint, iOS AVFoundation scanner
- **Phase 3 — AI Integration:** Claude provider, nutrient gap analysis, meal suggestions, iOS AI screens
- **Phase 4 — Polish:** Nutritionix provider, onboarding flow, data versioning for stale nutrition notifications, auth

## Key Decisions and Rationale

Full decisions log is in `calorie_tracker_architecture.md`. Key ones to be aware of:

- Nutrition stored at log time (not recalculated on read) — keeps history consistent and trends reliable
- No auth for now — `user_id = 1` hardcoded, all tables have `user_id` for future migration
- USDA for whole ingredients, Open Food Facts for barcodes — different data strengths
- Claude excluded from food logging — deterministic lookup is more accurate and cheaper

## When in Doubt

Read `calorie_tracker_architecture.md` before making any architectural decision not covered here. If something is ambiguous, ask rather than assume.
