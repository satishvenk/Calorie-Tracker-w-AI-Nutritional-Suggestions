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
| Vector Database | Chroma (local dev), Pinecone (production) |
| Embeddings | OpenAI text-embedding-3-small |
| RAG Framework | LangChain |
| Knowledge Corpus | USDA Dietary Guidelines, NIH Micronutrient Fact Sheets, peer-reviewed nutrition research |

## Architecture Principles

These are non-negotiable. Do not deviate from them without discussion.

1. **Deterministic systems for deterministic tasks.** Claude API is never used for food lookup or calorie calculation. Those use USDA/Open Food Facts. Claude is only used for nutrient gap analysis and meal suggestions.

2. **Adapter pattern for all external providers.** Barcode provider and LLM provider are both abstracted behind abstract base classes. Swapping providers is a config change, not a code change.

3. **Design for multi-user, build for single-user.** Every database table has a `user_id` column. Auth is stubbed (hardcoded `user_id = 1` in dev). Do not add real auth unless explicitly asked.

4. **Thin iOS client.** Business logic, AI calls, and data transformation live on the backend. The iOS app handles UI, camera, and data presentation only.

5. **API keys never touch the iOS client.** All external API calls are proxied through the backend.

6. **Nutrition values are stored at log time.** When an ingredient is added to a log entry, calculate and store the nutrition values immediately. Do not calculate nutrition dynamically on read. Historical logs must be immutable.

7. **Saved meal ingredients are copied on log, never referenced.** When a user logs from a saved meal, ingredients are copied into the log entry at that point in time. Editing a saved meal later does not affect historical log entries.

## API Response Assumptions

When working with external APIs (OpenFoodFacts, etc.), never assume response shape — always check for empty/null fields, padding blocks, and bad-data scaling issues before parsing.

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
│       ├── llm/                 # LLMProvider ABC + Claude implementation
│       └── rag/                 # RAGProvider ABC + LangChain/Chroma/Pinecone implementation
│           ├── base.py          # RAGProvider ABC
│           ├── ingestion.py     # Document loading, chunking, embedding pipeline
│           ├── retrieval.py     # Query pipeline, similarity search, reranking
│           └── corpus/          # Source documents (PDFs, markdown) — never commit large files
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
VECTOR_DB_PROVIDER=chroma          # or: pinecone (production)
OPENAI_API_KEY=                    # for embeddings only — not for LLM calls
PINECONE_API_KEY=                  # required when VECTOR_DB_PROVIDER=pinecone
PINECONE_INDEX_NAME=calorie-tracker-nutrition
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

## iOS / SwiftUI Conventions

### SwiftUI Gestures
When adding context menus or gestures in SwiftUI, attach them to the innermost relevant view — outer VStack/container gestures will intercept child interactions.

## Tool Usage

### Tooling Check
Before claiming an integration or MCP server is unavailable, check the actual tool list and configured MCP servers first.

## AI Integration

Claude is called in exactly two places:

1. **`POST /api/v1/ai/nutrient-gaps`** — analyzes average intake over past N days vs. user goals, returns structured JSON identifying gaps and food suggestions
2. **`POST /api/v1/ai/suggest-meals`** — takes user profile, meal history, frequent foods, and active gaps as context, returns structured meal suggestions as JSON

Both endpoints must ask Claude to respond in JSON only. Parse the response with a try/except and handle malformed JSON gracefully.

Claude never calculates exact calories for suggestions. Suggestions are inspirational — the user logs the actual meal with exact amounts via USDA lookup.

### RAG Context Injection (Phase 4.5)

Both AI endpoints are enhanced with RAG-retrieved context before the Claude API call. The flow is:

1. Identify the user's active nutrient gaps from logged data
2. Query the vector store using gap names as the retrieval query (e.g. "vitamin D deficiency dietary sources")
3. Retrieve the top-K most relevant chunks from the nutritional knowledge corpus
4. Inject retrieved chunks into the Claude prompt as grounding context
5. Claude generates suggestions informed by real research, not just training data

**This is an implementation detail of the `LLMProvider` — the endpoint contracts do not change.** The router and service layers are unaware of RAG. Only the Claude provider implementation changes.

The RAG layer must never be called for food lookup or calorie calculation. It is exclusively used to ground AI suggestions in nutritional research. The deterministic/AI boundary from Architecture Principle 1 is unchanged.

## Build Phases

Work through these in order. Do not start the next phase until the current one is complete.

- **Phase 1 — Foundation** ✅
- **Phase 2 — Barcode Scanning** ✅
- **Phase 3 — UI/UX:** Schema redesign (meal types, saved meals, diary log), diary day view, date navigator, empty states, error handling, food search improvements, visual polish
- **Phase 4 — AI Integration:** Claude provider, nutrient gap analysis, meal suggestions, iOS AI screens
- **Phase 4.5 — RAG Layer:** Nutritional knowledge corpus, document ingestion pipeline, vector store, retrieval integration into Claude provider, before/after eval comparison
- **Phase 5 — Polish:** Nutritionix provider, onboarding flow (capture age, `biological_sex_for_recommendations`, dietary preferences, health goals, calorie/macro targets — persisted server-side and linked to a phone or email so the profile survives reinstalls), data versioning for stale nutrition notifications, auth (replaces hardcoded `user_id=1`; required to make the onboarding linkage meaningful), rate limiting (slowapi) on FastAPI endpoints + notes on token bucket vs sliding window trade-offs

### Phase 3 — UI/UX Detail

**Schema changes (do these first, before any iOS work):**

1. Create Alembic migration that:
   - Adds a `meal_type` Postgres enum: `breakfast`, `lunch`, `dinner`, `snacks`
   - Creates `saved_meals` table (id, user_id, name, created_at)
   - Creates `saved_meal_ingredients` table (id, saved_meal_id, food_item_id, amount_g, unit, + nutrition snapshot columns)
   - Creates `daily_log_entries` table (id, user_id, date, meal_type, created_at)
   - Creates `daily_log_ingredients` table (id, log_entry_id, food_item_id, amount_g, unit, + nutrition snapshot columns)
   - Drops the existing `meals` table

2. Review the generated migration manually before running — confirm the `meals` table drop does not cascade into tables you want to keep.

**New/updated endpoints:**
- `GET /log/{date}` — full day view, ingredients grouped by meal_type
- `POST /log/{date}/{meal_type}` — add ingredients to a meal block
- `DELETE /log/entries/{entry_id}` — remove a log entry
- `GET /saved-meals` — list user's saved meals
- `POST /saved-meals` — create a saved meal
- `PUT /saved-meals/{id}` — update a saved meal
- `DELETE /saved-meals/{id}` — delete a saved meal
- `POST /log/{date}/{meal_type}/from-saved-meal/{id}` — copy saved meal ingredients into a log entry at log time

**iOS UI:**
- Diary day view with four fixed blocks: Breakfast, Lunch, Dinner, Snacks
- Date navigator (tap arrows or swipe to move between days)
- Each block shows ingredients logged + block-level nutrition totals
- Daily nutrition summary at top or bottom of day view
- Empty state per block: "Nothing logged yet — tap to add"
- Empty state for first-time user (no data at all): communicate that consistency drives better AI suggestions, e.g. "Log your first meal to get started — the more you track, the better your suggestions get"
- Saved meals library: browse, create, and log from saved meals
- Error handling: if USDA is unavailable during food search, show a banner ("Food search is temporarily unavailable — please try again") with a retry option. Do not fall back to Open Food Facts for name search — they serve different data.

### Phase 4.5 — RAG Layer Detail

Do not start Phase 4.5 until Phase 4 AI endpoints are working and the eval framework (30 test cases) is in place. You need a pre-RAG baseline to measure against.

**Step 1 — Corpus assembly**
Gather source documents into `backend/app/providers/rag/corpus/`. Do not commit large PDFs to git — add `corpus/` to `.gitignore` and document the sources in `calorie_tracker_architecture.md` instead. Minimum corpus:
- USDA Dietary Guidelines for Americans (current edition PDF)
- NIH Office of Dietary Supplements — fact sheets for: Vitamin D, Vitamin B12, Iron, Calcium, Magnesium, Folate, Potassium, Vitamin C
- 5–10 peer-reviewed nutrition research papers relevant to common deficiencies

**Step 2 — Ingestion pipeline** (`providers/rag/ingestion.py`)
- Load documents using LangChain document loaders
- Chunk with `RecursiveCharacterTextSplitter` — start with chunk_size=800, overlap=100
- Document your chunking decision in `calorie_tracker_architecture.md` with rationale
- Generate embeddings using OpenAI `text-embedding-3-small`
- Store in Chroma locally, Pinecone in production (controlled via `VECTOR_DB_PROVIDER` env var)
- Ingestion is a one-time offline script, not a runtime API endpoint

**Step 3 — Retrieval pipeline** (`providers/rag/retrieval.py`)
- Query interface: takes a list of nutrient gap names, returns top-K relevant chunks
- Use similarity search as baseline, add MMR (maximum marginal relevance) reranking to reduce redundancy
- Top-K default: 5 chunks. Tune based on context window budget and quality results.
- Retrieval must be async — it runs in the hot path of both AI endpoints

**Step 4 — Claude provider integration**
- Inject retrieved chunks into the system prompt as a `NUTRITIONAL CONTEXT` block before the user context
- Prompt Claude to prefer retrieved context over general knowledge where available
- Track retrieval latency separately from LLM call latency in structured logs
- If retrieval fails, fall back gracefully to non-RAG Claude call — never error the endpoint

**Step 5 — Evaluation**
- Re-run the existing 30 test cases against the RAG-enhanced pipeline
- Document before/after quality comparison with specific examples
- Record: retrieval precision, answer quality score, latency impact
- This comparison is the primary interview talking point for the RAG layer

## Key Decisions and Rationale

Full decisions log is in `calorie_tracker_architecture.md`. Key ones to be aware of:

- Nutrition stored at log time (not recalculated on read) — keeps history consistent and trends reliable
- No auth for now — `user_id = 1` hardcoded, all tables have `user_id` for future migration
- USDA for whole ingredients, Open Food Facts for barcodes — different data strengths, not interchangeable fallbacks
- Claude excluded from food logging — deterministic lookup is more accurate and cheaper
- Saved meal ingredients copied on log — editing a saved meal never corrupts historical entries
- meal_type is a Postgres enum (not a lookup table) — four fixed types that will not change
- RAG implemented inside `LLMProvider` — endpoint contracts unchanged, router/service layers unaware
- Chroma locally, Pinecone in production — same `RAGProvider` ABC, config-driven swap
- Corpus not committed to git — large files tracked in architecture doc instead
- OpenAI used for embeddings only — Claude remains the sole LLM for generation

## Post Phase 4.5 TODOs

Revisit these after Phase 4.5 is complete, before starting Phase 5.

1. **Local food_items cache search** — Add a `GET /food/search/local?q=` endpoint that searches the Postgres `food_items` table using `ILIKE` or `pg_trgm`. Provides instant results for previously scanned/searched foods without hitting external APIs. Becomes the first-pass search before falling back to the external provider (USDA or Nutritionix).

2. ~~**Improve OFF portion data for liquids/bottles**~~ — **DONE.** Fixed in Phase 3. Uses `serving_quantity` for gram weight, `product_quantity` for whole-package option. Per-100g correction logic was removed — it produced false positives (e.g. 1g gum serving inflated to 20,000 kcal/100g). OFF data is used as-is; will be replaced by Nutritionix in Phase 5.

## Git Conventions

- Do not include `Co-Authored-By` lines or any Claude/AI attribution in commit messages.

## When in Doubt

Read `calorie_tracker_architecture.md` before making any architectural decision not covered here. If something is ambiguous, ask rather than assume.