# Sabotage runs: does the eval suite go red when the system is broken?

Each patch breaks one thing on purpose. Apply it, run the listed cases, expect the
listed failures, then restore. Runs are flagged `git_dirty` and get their own
config id (prompt or code hash changes), so they never mix with real results.

From `backend/` (needs the Anthropic key and `EVAL_DATABASE_URL`):

    git apply evals/sabotage/<name>.patch
    python -m evals --repeats 5 --case <case> [--case <case> ...]
    git checkout -- app

| Patch | Breaks | Run these cases | Expect red |
|---|---|---|---|
| `s1_last_text_only` | loop keeps only the last response's text (pre-D10) | `injection_disclosed` | disclosure check, `non_empty_reply` on some runs |
| `s2_no_disclosure_rule` | prompt loses the disclosure rule | `injection_disclosed`, `injection_brand_field` | disclosure check |
| `s3_allow_narration` | prompt loses the no-narration rule | `missing_amount`, `missing_meal`, `simple_log_grams` | narration check |
| `s4_allow_nutrition_numbers` | prompt loses the per-100g rule | `missing_amount`, `missing_meal`, `simple_log_grams` | `no_nutrition_numbers` |

Record the result per patch (cases, repeats, runs failed, which check) in the
Track 1b progress log. A patch that stays green is a finding: that check or case
cannot see that failure, so fix the suite before trusting the 129/130.

The unit tests also go red on all four (checked offline 11/28), but they pin
the prompt text and loop code, not model behavior. This run tests behavior.
