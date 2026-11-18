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
**Decision:** Each preview covers a single item and has its own `preview_id`, minted by the preview tool (not the API's `tool_use` id). States: `pending` (waiting for the user), `approved` (user clicked approve; intent recorded), `completed` (the write succeeded; prevents double logging), `rejected`, `superseded` (a newer preview replaced it; the old one is moved to this state when the new one is created, ideally in the same transaction), and `expired` (the user never responded and the session went stale). If the write fails after approval, the preview stays `approved`, and the card shows an error with a Retry button that calls the same endpoint. Writes are only ever initiated by a user click, never by a model tool call. Previews are stored in a Postgres table (revised from in-memory on 2026-11-17).
**Alternatives considered:** Using the provider's `tool_use` id as the handle; tying storage to the provider's id format conflicts with the swappable-provider adapter principle, though it would have worked as a key. In-memory storage: rejected because every deploy or restart clears previews, and with more than one worker an Approve request can land on a worker that never saw the preview. Redis: native expiry and atomic claims, but a new piece of infrastructure to run; revisit if needed.
**Why:** Even a single-user app can run multiple processes on one server, so previews need shared storage. Conversation history is also moving to a shared table (keyed by conversation id), so a Postgres preview table adds no new infrastructure. A preview must be claimed atomically (first Approve wins), for example with an update that only succeeds while the status is still `pending`. Edge case to handle: after a restart the history may mention a preview that has expired, so the card should show a clear "expired" state and the model should be able to regenerate it.
**What broke / what surprised me:**
**What I'd change:**
**Numbers:**

## D4: Hide search results with no calories  (2026-11-17)
**Decision:** Results with no calorie value per 100g are hidden from the model and the user. Missing macros are acceptable; calories are non-negotiable. Filtering happens in our code after the provider call, so there's no fixed-count contract: the tool returns up to N valid results, possibly zero. The tool result distinguishes "the query found nothing" from "results were found but none were usable."
**Alternatives considered:** Passing invalid results through with a valid/invalid flag. _TODO: confirm in your words._
**Why:** There's no point logging food whose calories can't be determined. Unit filtering (grams only) was ruled out: every food supports grams via per-100g values.
**What broke / what surprised me:** Providers can't filter, so we over-fetch and trim. _TODO_
**What I'd change:**
**Numbers:**

## D5: Conversation history stored on the backend  (2026-11-17)
**Decision:** The backend stores the conversation history, keyed by a conversation id, in a shared table. The app sends only the new message and the id. _TODO: confirm in your words._
**Alternatives considered:** The app sends the full history with every request. Rejected: cumbersome, and intercepting and sending faulty API requests is trivial. A forged history could contain forged tool results.
**Why:** Reliability and accuracy matter for this app, so state shouldn't travel through the API. Authentication proves who is calling, not that the content is honest; with server-held history, our code is the only author of tool results.
**What broke / what surprised me:**
**What I'd change:**
**Numbers:**

## D6: Preview edits and superseding  (2026-11-17)
**Decision:** The preview card has a portion dropdown and an amount field; changes recompute nutrition in code and update the stored pending preview, so what Approve writes is what the user saw. A new preview supersedes only the specific preview it replaces: the model passes `replaces_preview_id`, and code validates it (exists, same user and conversation, status pending) before superseding. _TODO: confirm in your words._
**Alternatives considered:** Superseding all pending previews in the conversation. Rejected: previews are per item, so editing the skyr would kill the burrito preview. The app sending portion and amount at approve time with recomputation then.
**Why:** Only the model can tell which card the user means, but code must verify the id because the model can be wrong or influenced by injected text.
**What broke / what surprised me:**
**What I'd change:**
**Numbers:**
