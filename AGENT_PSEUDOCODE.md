# AGENT_PSEUDOCODE.md

Pseudocode for the agent layer, agreed before the code was written. I made the design decisions and wrote the pseudocode; the code was written from it with Claude Code. The reasoning is in `DECISIONS.md`. Failure paths are covered only where noted.

## Invariants (check every change against these)

1. Writes only ever start from a user click in the app. The model has no write tool.
2. The model handles language (interpreting the message, choosing tools and search terms). Provider databases handle lookup and nutrition math.
3. Every tool the model holds is read-only or propose-only.
4. Calories are required: results with no calorie value are never shown.

## 1. Agent loop

One user message can mean several API calls. The history is stored on the backend, keyed by conversation id (the app never sends history).

```
messages.append(user_msg)
repeat up to MAX_STEPS times:
    response = call_api(messages, tool_catalog)
    messages.append(response)
    if no tool requests in response:        # model is finished; this is the final text
        break
    for each tool request in response:
        result = run tool by name with its input     # result carries the tool_use_id
    messages.append(all results, one message, one result block per request)

if MAX_STEPS reached without break:
    return error: "couldn't finish that in one go, try a simpler request"

return { text: final message text, previews: previews collected from tool results }
```

Notes:
- The check sits right after each API response, because only a fresh response says whether the model wants more work.
- Tool results go back to the model, never straight to the user. The preview data reaches the app separately, built by our code from tool results (not parsed from model text).
- On approve, the app calls an endpoint directly. Nothing is appended to history: the model learns that the item was logged by calling `get_preview`, which returns `completed` (D2 amendment).
- Open: the `MAX_STEPS` value, and whether the model may retry a search itself within one user message (needs a retry cap).

## 2. Tool: search_food_provider(query)

One query string per call. "Burrito and skyr" is two parallel calls.

```
search_food_provider(query):
    results = FoodService.search(query, page_size=25)      # over-fetch because we filter after
    usable = results.filter(r -> r.calories_per_100g is not None)   # 0 kcal is valid; check None, not truthiness
    if usable is empty:
        if results is empty:
            return { text: "no results found for <query>", results: [], hidden_count: 0,
                     reason: "none_found" }
        else:
            return { text: "found results for <query> but none had calorie data",
                     results: [], hidden_count: results.len, reason: "all_missing_calories" }
    else:
        return { text: "found the following entries",
                 results: usable[0:5],       # each: external_id, source, name, brand, calories/protein/carbs/fat per 100g
                 hidden_count: results.len - usable.len, reason: null }
```

Notes:
- `external_id` must be in each returned result: it's how the model refers to its pick when asking for a preview.
- Only offer the user what the tools can do (no "add it manually" until that tool exists).
- To handle later: provider-down errors; truncating `name`/`brand` length (they come from outside providers and flow into model context, the injection path).

## 3. Tool: log_food_preview (draft, still being refined)

Each preview covers a single item and has its own `preview_id`. States and storage (Postgres): see D3.

```
log_food_preview(external_id, serving_type, serving_count, meal_type, date, replaces_preview_id=None):
    1. resolve external_id to a stored food item (get_or_fetch); error to model if not found
    2. convert serving_type/serving_count to grams (grams always work; portion labels use the food's portion gram_weight)
    3. compute nutrition in code from per-100g values; error to model if it can't be computed
    4. in ONE transaction:
         if replaces_preview_id given:
             lock the row, then validate: preview exists, same user, same conversation,
             status is pending or approved (approved = write failed, Retry showing; D6 amendment)
             (the database row is the source of truth, not text in the message history)
             set it to superseded
         insert the new preview with status = pending and replaces_preview_id = the replaced card
    5. return to the model: short text summary that INCLUDES the preview_id, or an error message
    6. add a structured block { type: "food_preview", data: {...} } to the blocks list for the app
```

Notes:
- Only the preview being replaced is superseded; other pending previews (e.g. the burrito when the skyr is edited) are untouched. The model must send `replaces_preview_id` because only it can tell which card the user means.
- If validation fails, return an error result to the model (same message for "not found" and "not yours", so ids can't be probed), so it can tell the user or create a fresh preview without `replaces_preview_id`.
- Card: portion dropdown and amount field. On change, the app calls an endpoint that recomputes nutrition in code and updates the stored pending preview, so Approve writes exactly what the user saw. The app never computes nutrition.
- Approve endpoint: claim the preview atomically (pending to completed), write the log entry in the same transaction. On failure the card shows an error with a Retry button.
- On success (D2 amendment, not built yet): the card changes to a "Logged" state (food, amount, meal), the Confirm button goes away, and the diary refreshes from the returned day. The app shows this from the endpoint's response, not from model text. On a repeat approve, `approve()` returns `already_completed` with no day, so the app shows the same "Logged" state and refetches the diary.
- Portion label that doesn't match: implemented as an error to the model that lists the food's available portions (so it can pick again or ask the user), not a silent fall back to grams, because "2 tbsp" treated as 2 grams would be wrong.
- Decided (D3 amendment): no policy cap on amounts. The only limit is the storage ceiling of the columns (999,999.99), checked at preview time for the amount, portion quantity and every scaled nutrition value, with a clean error that names the field.
- Decided: if the user gives no amount, the model asks before creating a preview (never guesses a default). Reason: a default preview invites the user to accept it without checking, especially users with limited tracking experience, while asking signals that an amount is needed for an accurate entry.

## 4. Tool: get_preview (draft)

Read-only. Lets the model check a card's current values after the user has edited it in the app (see D6). The system prompt should tell the model to call it before changing or discussing an existing card.

```
get_preview(preview_id):          # the model passes ONLY preview_id; user and conversation come from the backend
    1. look up the preview row: id matches, same user, same conversation
       (database row is the source of truth; no cache, so no staleness from this tool)
    2. if no row: return error "That preview doesn't exist."
       (same message whether it's missing or belongs to someone else, so ids can't be probed)
    3. if the card is superseded: follow replaced-by links (the row whose replaces_preview_id
       is this card, then that card's successor, ...) until a card that is not superseded,
       at most 10 hops
    4. report each card's status, treating a pending preview older than the TTL as expired
    5. return to the model, as text: the card's OWN values (preview_id, status, food, amount,
       portion, meal type, date, nutrition) and, if step 3 found one, the same fields for the newest card
    6. unexpected errors: handled by the loop's generic tool-error path (logged, generic message to the model)
    NOTE: no UI block. The card is already on screen; a block would show a duplicate.
```

Notes:
- Shape checks (step "incomplete object") are not needed: the table's NOT NULL columns already prevent incomplete rows.
- Decided (D6 amendment): only a `pending` or `approved` card can be replaced. For `rejected` and `expired` cards the model makes a fresh preview from that card's values with no `replaces_preview_id`. For `superseded` cards the model uses that card's own values if the user means it ("the first one"), otherwise the newest card's; it replaces the newest card if that is pending or approved. When the card (or the newest card) is `completed`, the model does not edit it: editing already-logged entries is out of scope for this tool and would be its own tool; the app already supports editing logged entries. The model should say the entry is already logged and can be changed in the diary. Read-only questions about a completed card can still be answered from its stored values.
- Decided: a card has at most one successor (unique `replaces_preview_id`), so the chain is a straight line.
- Decided and built: a completed preview stores `logged_ingredient_id`, the log row its approval created, so a future edit tool can go from a card to its entry. The link is cleared (not blocked) if the user deletes the logged entry in the diary.

## Status (2026-11-23)
Section 4 (`get_preview`, with the chain walk) and the `replaces_preview_id` column are built and tested. Earlier, code was written from sections 1 to 3: `app/agent/` (loop, tools, prompt), `app/services/preview_service.py` (create/supersede/approve/reject), `FoodPreview` model + migration. Not built yet: the card-edit endpoint (D6), the conversation history table (D5), HTTP endpoints (chat, approve, reject), iOS card (including its "Logged" state).
