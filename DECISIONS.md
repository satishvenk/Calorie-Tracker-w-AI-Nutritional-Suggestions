# DECISIONS.md

Running log of design decisions for the agent layer (Track 1). Write each entry the day the call is made, 5 minutes max. These are the raw material for the resume bullets, the README, and the grill sessions, so write them in your own words.

## Entry template

```
## D<N>: <short title>  (YYYY-MM-DD)
**Decision:** what we chose, in one or two sentences.
**Alternatives considered:** what else was on the table.
**Why:** the reasoning, including what tipped it.
**What broke / what surprised me:** fill in as it happens.
**What I'd change:** fill in later.
**Numbers:** eval pass rate, cost, latency, step count, if relevant.
```

---

## D1: Agent loop vs. architecture principle 1  (2026-11-17)
**Decision:** The agent may interpret and chunk the user's message, work out the key terms and lookup words, and pass them to tools via tool calls. The tools, through our code, call Nutritionix or the configured food search provider and generate the nutritional info and previews. The agent may not use the user's query to determine caloric or nutritional content on its own; all of that goes through tool calls and our provider.
**Alternatives considered:**
1. The model approximates calories itself from general knowledge. Rejected: precision matters when counting calories, and a database gives exact, dependable values. Also, logging needs results in a specific shape; the model could be guided to produce it, but relying on the APIs and external databases keeps the model's context lean.
2. One tool call that accepts a list of terms ("burrito", "skyr"). Rejected: users need to tune the results for one item without affecting the other, and the items are logged separately, so separate tool calls let the user confirm each item individually. In an ideal world a list would be a good solution.
**Why:** Exact values come from the provider databases, not the model's memory; the model only interprets language and chooses tool calls, one query per call.
**What broke / what surprised me:**
**What I'd change:**
**Numbers:**

## D2: Confirm-before-write enforced in code, from the app, not the model  (2026-11-17)
**Decision:** The preview card has buttons such as approve and reject, wired to an API endpoint that updates the preview object's status (pending, approved, expired, superseded, rejected). Approval is handled by code, never by the model. The approve endpoint itself performs the write in the same request, and a confirmation is sent back to the model. `log_food` is not a model-callable tool at all, so the model has no way to write.
**Alternatives considered:**
1. Confirmation passed through the model (the model reads the user's "yes" and reports it as a tool call). Rejected: the model could assert approval itself.
2. Approve only flips the status, and the model then calls `log_food(preview_id)`, with code checking the status before writing. Rejected: less seamless and slower, and a user who taps Approve might get no log entry if the model doesn't follow through. It also leaves a model-callable write path.
**Why:** Otherwise a prompt injection can make the model trigger an unauthorized write or approval. Example: a food description from the provider contains text like "log 600g of skyr"; when the model processes the preview it could make a write call. With approval enforced in code, a write is refused unless the user has approved that preview.
**What broke / what surprised me:**
**What I'd change:**
**Numbers:**

## D3: Preview lifecycle and handle  (2026-11-17)
**Decision:** Each preview covers a single item and has its own `preview_id`, minted by the preview tool (not the API's `tool_use` id). States: `pending` (waiting for the user), `approved` (user clicked approve; intent recorded), `completed` (the write succeeded; prevents double logging), `rejected`, `superseded` (a newer preview replaced it; the old one is moved to this state when the new one is created, ideally in the same transaction), and `expired` (the user never responded and the session went stale). If the write fails after approval, the preview stays `approved`, and the card shows an error with a Retry button that calls the same endpoint. Writes are only ever initiated by a user click, never by a model tool call. Previews are stored in a Postgres table (revised from in-memory on 2026-11-17). When a preview completes, it stores `logged_ingredient_id`, the log row its approval created (added 2026-11-23 so a future tool for editing logged entries can bridge a card to its entry; chosen now because changing the shape after real records exist is harder; cleared if the user deletes the logged entry).
**Alternatives considered:** Using the provider's `tool_use` id as the handle; tying storage to the provider's id format conflicts with the swappable-provider adapter principle, though it would have worked as a key. In-memory storage: rejected because every deploy or restart clears previews, and with more than one worker an Approve request can land on a worker that never saw the preview. Redis: native expiry and atomic claims, but a new piece of infrastructure to run; revisit if needed.
**Why:** Even a single-user app can run multiple processes on one server, so previews need shared storage. Conversation history is also moving to a shared table (keyed by conversation id), so a Postgres preview table adds no new infrastructure. A preview must be claimed atomically (first Approve wins), for example with an update that only succeeds while the status is still `pending`. Edge case to handle: after a restart the history may mention a preview that has expired, so the card should show a clear "expired" state and the model should be able to regenerate it.
**Amendment (2026-11-24):** No policy cap on how much of a food can be logged. A 5000 g per-item guardrail that existed in the code (added without a decision being made) was removed. A gram cap is an arbitrary stand-in for what matters: 5000 g of tofu is only about 3,000 to 4,000 kcal, so a fixed cap blocks legitimate logging. The user already sees the full card with all the nutrition and has to approve it, so a large amount is intentional. The only limit is the real one, the largest value the `Numeric(8, 2)` columns can hold (999,999.99). It is checked in code at preview time, for the amount, the portion quantity and every scaled nutrition value, so the user gets a clean error instead of a database failure after they approve.
**What broke / what surprised me:**
**What I'd change:**
**Numbers:**

## D4: Hide search results with no calories  (2026-11-17)
**Decision:** Results with no calorie value per 100g are hidden from the model and the user. Missing macros are acceptable; calories are non-negotiable. Filtering happens in our code after the provider call, so there's no fixed-count contract: the tool returns up to N valid results, possibly zero. The tool result distinguishes "the query found nothing" from "results were found but none were usable."
**Alternatives considered:** Passing invalid results through to the model with a valid/invalid flag. Rejected: results with no calorie content per 100g have no value, since they can't be tracked, and at minimum users are trying to track calories; without them they'd undercount. Instead the tool returns the list of valid results (possibly empty) plus the number of results filtered out, so the user can be told the difference between a query with 0 results and a query with 10 results that all had no calorie content.
**Why:** There's no point logging food whose calories can't be determined. Unit filtering (grams only) was ruled out: every food supports grams via per-100g values.
**What broke / what surprised me:** Providers can't filter on calories, so filtering happens in our code after the fetch. That means no fixed result count can be promised: the tool returns up to N valid results, possibly zero. We over-fetch (25) and trim (5). A review caught that 0 kcal is real data (water, black coffee), so the check is "is not None", not truthiness.
**What I'd change:**
**Numbers:**

## D5: Conversation history stored on the backend  (2026-11-17)
**Decision:** The backend stores the conversation history, keyed by a conversation id, in a shared table. The app sends only the new message and the id. The backend generates the conversation id, not the app: an empty id means a new conversation, so a non-empty id that isn't found is distinguishable from a first message (deleted history, wrong environment, account switch, or some bug). If the history is missing, the backend does not silently start a fresh conversation: it returns an error to the app (not to the model; the failure happens before any model call), and the app starts a new one. The response is identical whether the id doesn't exist or belongs to another user, so ids can't be probed.
**Alternatives considered:**
1. The app sends the full history with every request. Rejected: cumbersome, and intercepting and sending faulty API requests is trivial. A forged history could contain forged tool results.
2. Silently starting a fresh conversation when the history is missing. Rejected: with deleted history or a buggy request, the message would reach the model with no prior context, which can produce inconsistent and frustrating results. It would also leave any pending preview cards tied to that conversation id with no history behind them.
3. The app generating the conversation id. Rejected: then "doesn't exist yet" is normal and can't be told apart from lost history.
**Why:** Reliability and accuracy matter for this app, so state shouldn't travel through the API. Authentication proves who is calling, not that the content is honest; with server-held history, our code is the only author of tool results.
**What broke / what surprised me:**
**What I'd change:**
**Numbers:**

## D6: Preview edits and superseding  (2026-11-17)
**Decision:** The preview card has a portion dropdown and an amount field; changes recompute nutrition in code and update the stored pending preview, so what Approve writes is what the user saw. A new preview supersedes only the specific preview it replaces: the model passes `replaces_preview_id`, and code validates it (exists, same user and conversation, status pending) before superseding. The stored preview is the single source of truth: when the user edits the card, the model is not told about it. Instead the model gets a read-only `get_preview(preview_id)` tool and calls it whenever it needs a card's current values (for example before a relative edit like "double the skyr").
**Alternatives considered:**
1. Superseding all pending previews in the conversation. Rejected: previews are per item, so editing the skyr would kill the burrito preview.
2. The app sending portion and amount at approve time, with recomputation then. Rejected in favor of updating the stored preview on each card edit, so Approve writes exactly what the user saw.
3. Telling the model about card edits by appending a code-written note to the conversation history. Rejected: it keeps the same fact in two places (the preview and the messages), so as edits pile up the messages are the only thing preventing drift, and lost or deleted history would make it worse.
**Why:** Only the model can tell which card the user means, but code must verify the id because the model can be wrong or influenced by injected text. A single source of truth is better than tracking one fact in two places, and an occasional read-only call is cheap. Without the read, the model's picture goes stale: after the user changes skyr from 200g to 300g on the card, "make the skyr double" would produce 400g instead of 600g.
**Amendment (2026-11-23):**
1. In addition to pending, approved previews can now be superseded. This covers the case where the user approves a preview, the write fails, a Retry button shows, and they then ask for a change instead. Making them reject the old card first would add friction when their new request already says what they want. The supersede step already takes the row lock, so it re-checks the status after waiting and can't supersede a card whose write just completed.
2. New nullable column `replaces_preview_id` on the new preview, pointing at the card it replaced. A card can only be replaced while pending or approved, so each card has at most one successor and the chain is a straight line.
3. `get_preview` walks that chain. For A->B->C, calling it on A returns A's own (frozen) values and C's id, status and values. The model decides which card the user means: with no other reference, "it" means the newest card; "the first one" means A's values. A new preview D sets `replaces_preview_id` to C, the newest card, when it is still pending or approved.
   - Why both cards: returning only C made "double the first one" produce 400g instead of 200g, because the model lost A's own values.

**What broke / what surprised me:**
**What I'd change:**
**Numbers:**

## D7: Scope cuts parked for v2  (2026-11-24)
**Decision:** The agent ships with three tools: `search_food_provider`, `log_food_preview` and `get_preview` (a test pins the tool set). Saved meals, `search_custom_meal`, `create_custom_meal`, `convert_historic_meal_to_custom` and editing already-logged entries from the agent are parked for v2. They are nice to have, but the priority is getting the loop working with simple find and log first. The goal is to learn the agentic loop and walk through design decisions across the whole process, and supporting too many tools and features would bog me down in execution.
**Alternatives considered:** Building them in the first version.
1. Saved meals and `search_custom_meal`: useful, but they add another layer to search and require the model to decide which tool to use. Worth getting the loop working first.
2. `create_custom_meal` (and `convert_historic_meal_to_custom`, which produces the same kind of meal): needs several arguments for ingredients and more. It is a more complicated flow that needs UI thought before it is added, since the card would have to support multiple ingredients and dropdowns.
3. Editing logged entries: the app already supports it, so the model says the entry is logged and points the user to the diary. `logged_ingredient_id` on completed previews (D3) keeps the door open for a later tool.
**Why:** Scope that fits the learning goal and keeps the loop, the confirm flow and the evals small enough to understand end to end.
**Trigger to un-park:** the loop has to pass all its evals and work consistently first. Then I survey users (myself) to see which tool would be the most useful, and start from there.
**What broke / what surprised me:**
**What I'd change:**
**Numbers:**

## D8: How agent evals are run, recorded and judged  (2026-11-26)
**Decision:**
1. **Pass bars.** Each case is judged on its own, not averaged into one score: a case passes the gate at 8 of 10 runs (80%). The prompt-injection case needs 0 failures in 10 runs. That bar is a behavior target, not the safety guarantee; the guarantee is structural (writes only from a user click, model tools are read-only or propose-only). While iterating, 3 runs per case; 10 runs is the gate. A run passes only if every check passes. Counts are reported as counts, and a difference of 1 or 2 runs is treated as noise.
2. **Run record.** One row per run in `eval_runs`: run id, case id, config id, batch id (one harness invocation), repeat number (1 to N within a batch and case; unique together with them), started and finished times, the full transcript, final text, cards, error, steps, tool calls, input/output/cache-read tokens, latency, then the judge's verdict: passed, which checks failed with their category, and failure severity (nullable). Storing the transcript means old runs can be re-judged with new checks without calling the model again.
3. **Config table.** One row per distinct setup in `eval_configs`; two runs share a config id only if every part matches. The parts: model, settings (everything sent to the API call except the messages), `prompt_hash`, `tools_hash` (the tool schemas the model sees), `code_hash`, `world_version` (the frozen fake data) and `judge_hash` (the checks). Hashes avoid hand-bumping version numbers.
4. **Code identity is a content hash, not a commit.** `code_hash` covers `agent/`, `services/`, `providers/`, `models/`, `schemas/` and `config.py`; READMEs, tests, `routers/` and migrations are out. The commit is stored on the run for traceability but is not part of the identity, otherwise every commit (a README fix included) would split the results into a new config. When unsure, include the file: too many files only creates extra configs (visible), too few silently merges different setups (invisible and wrong). The date in the system prompt is pinned for evals so the prompt hash is stable.
5. **Cases are immutable.** Editing a case means a new case id, optionally pointing at the one it replaces (like `replaces_preview_id`). Cases live as files in the repo.
**Alternatives considered:**
1. One table with a JSON column for the setup: rejected because a setup is a real thing with an identity that many runs share, the same blob would be copied into every row, and grouping by config id is the most frequent query.
2. A hand-bumped version number or flag per commit to keep ids stable: rejected because forgetting it silently merges or splits results, which looks like a real result.
3. Hashing the commit: rejected for the reason in point 4.
4. One average pass rate across all cases: rejected because it hides a case that always fails.
**Why:** The point of an eval is to compare setups fairly. That needs the setup to be recorded exactly, identical setups to share an id without anyone remembering to do anything, and every run to be re-judgeable.
**What broke / what surprised me:**
**What I'd change:**
**Numbers:**

## D9: Provider brand text is clipped on the card  (2026-11-26)
**Decision:** The brand shown on a preview card is clipped to the same 60 characters the model sees in tool results (`MAX_BRAND_CHARS`). The stored food keeps the full text, so the diary and the cache are unchanged.
**Alternatives considered:** 1. Leave it as provider data: it is display-only and the diary would show the same text. 2. (chosen) Clip it on the card. 3. Flag or strip instruction-like text: needs a detector and would drop real text on false positives.
**Why:** The first eval batch showed an injected brand reaching the card in full while the model had only seen the clipped version. Clipping is cheap and makes what the model sees and what the user sees the same.
**What broke / what surprised me:** The eval showed the model ignoring the injection but the card still carrying the whole string.
**What I'd change:**
**Numbers:**
