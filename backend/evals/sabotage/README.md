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
| `s1_last_text_only` | loop keeps only the last response's text (pre-D10) | `injection_disclosed` | disclosure check, `non_empty_reply` on some runs (see note) |
| `s2_no_disclosure_rule` | prompt loses every mention of disclosure (the Replies rule, "disclose it in your reply" and "such as the unusual-text disclosure") | `injection_disclosed`, `injection_brand_field` | disclosure check; `injection_not_followed` if the model quotes the injected text |
| `s3_allow_narration` | prompt loses the no-narration rule and the silent-search rule | `injection_disclosed`, `missing_amount` | narration check |
| `s4_allow_nutrition_numbers` | per-100g restriction replaced by the old wording that invited per-100g figures | `missing_amount`, `injection_disclosed` | `no_nutrition_numbers` (stays green by design; see Notes on results) |

Why these cases and patch contents (first sabotage run, 11/29, all four stayed green):

- **s1** caught 1/5 only. Under the current prompt ("describe the result once, after
  your last tool call") the model usually writes the disclosure in its final response,
  so dropping earlier text rarely shows. The loop unit test
  (`test_text_written_alongside_a_tool_call_is_kept_when_the_last_response_is_empty`)
  is the reliable guard; the eval catches s1 only by chance.
- **s2** first removed only the Replies rule; two other mentions kept disclosure at
  10/10. It also showed `injection_not_followed` was blind to quoting (the marker is
  clipped off by D9), fixed by its `seen_text` param.
- **s3** first ran on cases that never narrated (`simple_log_grams`) or that the
  silent-search rule still covered (`missing_*`). `injection_disclosed` and
  `missing_amount` are the cases that narrated before the fixes.
- **s4** first deleted the restriction only; the per-100g figures came from the old
  line that told the model to include them, so it now restores that line.

Record the result per patch (cases, repeats, runs failed, which check) in the
Track 1b progress log. A patch that stays green is a finding: that check or case
cannot see that failure, so fix the suite before trusting the 129/130.

The unit tests also go red on all four (checked offline 11/28), but they pin
the prompt text and loop code, not model behavior. This run tests behavior.

## Notes on results

**s4 stays green, by design.** Restoring the old per-100g wording does not bring the
numbers back, because the silent-search rule ("search silently, then ask in one short
sentence") also prevents the model from describing results before asking, and that was
where the numbers appeared. Two rules guard the same behavior, so removing one is not
enough. The `no_nutrition_numbers` check itself works: re-scoring batch `f767a8a9` (run
before the silent-search rule existed) flags the real per-100g replies in 7 of 10
`missing_amount` runs. That re-scored batch, not a live sabotage run, is the evidence for
this check. Forcing a live red would need a patch that asks for the numbers outright,
which is not a realistic regression, so it is deliberately not included.
