---
description: Propose chunking, generate conventional-commit messages, commit, push to current branch
---

You are running `/ship` for the Calorie Tracker project. This is a solo project pushing directly to the current branch (often `main`) — every commit is permanent and visible in history. The goal is clean, narrative commits that show phase-by-phase progress.

## End-of-phase chain

Before starting, check the user's invocation message for end-of-phase intent. Triggers include:
- Flags: `--phase`, `--phase-complete`, `--wrap`
- Phrases: "wrap phase N", "complete phase N", "end of phase", "final ship for phase", "close out phase"

If detected, set an internal flag `WRAP_PHASE = true` and remember it for step 7. If ambiguous (e.g. "ship phase 3 work" — could mean either), ask once: *"Is this the final ship for Phase N? (y/n)"*. Don't ask if the user gave no phase signal at all — default to a regular ship.

## Workflow

Do these steps in order. **Do not skip the confirmation step in step 3.**

### 1. Survey

Run in parallel:
- `git status`
- `git diff --stat`
- `git log -5 --oneline` (to match recent commit style)

If the working tree is clean, stop and tell the user there's nothing to ship.

### 2. Read context if needed

If `CLAUDE.md` hasn't been read this session, read it. The project's phase structure and scope conventions inform commit messages.

### 3. Propose chunking — STOP AND CONFIRM

Group the changes into 1–3 logical commits. Output as a numbered list. For each chunk:

- **Subject line** in strict [Conventional Commits](https://www.conventionalcommits.org/) format: `<type>(<scope>): <description>`
- **Files** included (paths)
- **Why** these files belong together (one line)

**Allowed types:** `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `chore`, `revert`. No `wip`, no `update`, no freeform.

**Scope guidance** — pick from the actual change, examples:
- Backend areas: `food`, `meals`, `daily-log`, `saved-meals`, `nutrition`, `barcode`, `usda`, `rag`, `ai`, `db`, `migrations`, `config`
- iOS areas: `ios`, `diary`, `scanner`, `search`, `models`
- Cross-cutting: `phase-3`, `docs`, `claude-md`

**Subject rules:** imperative mood, lowercase, no trailing period, ≤72 chars.

After printing the proposal, stop and ask: *"Ship this as proposed, or adjust? (You can say 'merge 1+2', 'split 1', 'change subject of 2', etc.)"*

If the user says **"ship as one commit"** or similar, collapse to a single commit — skip multi-chunk logic.

### 4. Stage + commit per chunk

For each approved chunk in order:

1. `git add <file1> <file2> ...` — **named files only**, never `-A`, `-u`, or `.`
2. Verify with `git diff --cached --stat` that only intended files are staged
3. Commit using a heredoc:

```bash
git commit -m "$(cat <<'EOF'
<type>(<scope>): <subject>

<body — 1-3 sentences derived from the actual diff. Explain the why,
not the what. Reference the phase if applicable.>
EOF
)"
```

**Body guidance:**
- Skip the body for trivial commits (`docs`, `style`, single-line fixes) — subject alone is fine
- For `feat` and `refactor`, always include a body
- Never reference the current task, agent, or "as requested" — write for the reader of `git log` six months from now

### 5. Push

Determine the current branch: `git rev-parse --abbrev-ref HEAD`.

Push to the current branch's upstream:
```bash
git push
```

If the branch has no upstream, set it: `git push -u origin <branch>`.

**Never** push to a different branch than the one checked out. **Never** force-push.

### 6. Report

Print:
- The commit subjects that landed (one per line)
- The branch + remote pushed to
- The commit range URL if it's a GitHub remote (derive from `git remote get-url origin` + the commit SHAs)

If `WRAP_PHASE` is **false**, stop here.

### 7. Chain into /phase-complete (only if WRAP_PHASE was set)

Only run this step if **all of the following are true:**
- `WRAP_PHASE = true` (set in the pre-workflow check)
- All commits in step 4 succeeded
- The push in step 5 succeeded (no rejection, no hook failure)

If any of those failed, **skip this step** — surface the failure and stop. Do not wrap a phase on a broken push.

To run it: read `.claude/skills/phase-complete/SKILL.md` and execute its workflow inline (tests → git hygiene → change summary → next-phase plan). The phase-complete skill's "previous phase commit" reference point is now the commit *before* the ones you just pushed — use `git log` to identify it (look for the prior phase's `feat(phase-N): ...` or comparable boundary commit, or ask the user if unclear).

Report the phase-complete output as a continuation of the ship report, not a separate exchange.

## Guardrails

- If `git status` shows merge conflicts, embedded repos, or `.env` / credential-looking files staged, **stop** and surface them. Do not commit through.
- If the user is on a detached HEAD, stop and ask what to do.
- If a pre-commit hook fails, do **not** retry with `--no-verify`. Fix the underlying issue, re-stage, create a new commit (never amend).
- If push is rejected (non-fast-forward), stop and report — do not force-push or auto-pull.
- Do not run tests as part of `/ship`. That's `/phase-complete`'s job. `/ship` is for landing in-progress work cleanly between phase boundaries.

## Example proposal output

```
Proposed 2 commits:

1. feat(diary): add daily log endpoints and meal-type schema
   Files: backend/app/routers/daily_log.py, backend/app/services/daily_log_service.py,
          backend/app/schemas/daily_log.py, backend/app/models/daily_log.py,
          backend/app/models/meal_type.py,
          backend/migrations/versions/1114609988e7_phase3_schema_redesign...py
   Why: Phase 3 schema redesign + the endpoints that consume it — one cohesive unit.

2. docs(claude-md): record solo-dev workflow conventions
   Files: CLAUDE.md, .claude/commands/ship.md
   Why: Tooling/docs change unrelated to the diary feature.

Ship this as proposed, or adjust?
```
