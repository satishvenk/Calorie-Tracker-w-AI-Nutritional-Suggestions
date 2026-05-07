---
name: phase-complete
description: Run end-of-phase checklist for the Calorie Tracker project — tests, git hygiene, change summary, and next-phase draft. Use when the user says "phase complete", "wrap up phase N", "ship phase N", or otherwise signals a phase is done.
---

# Phase Complete

Run the end-of-phase checklist for the Calorie Tracker project. Phases are defined in `CLAUDE.md` under **Build Phases** (Phase 1 — Foundation, Phase 2 — Barcode Scanning, Phase 3 — UI/UX, Phase 4 — AI Integration, Phase 4.5 — RAG Layer, Phase 5 — Polish).

Do each step in order. Report findings as you go — do not silently fix issues without surfacing them.

## Step 1 — Run tests

Backend:
```bash
cd backend && python -m pytest -q
```
If the test suite is missing or empty, say so explicitly rather than reporting success. iOS tests are run from Xcode — note that they must be run manually if iOS code changed.

## Step 2 — Check git hygiene

Run these in parallel:
- `git status` — list untracked files and modified files
- `git diff --stat HEAD` — size of pending changes
- `git ls-files --others --exclude-standard | xargs -I {} sh -c 'test -d "{}/.git" && echo "EMBEDDED REPO: {}"'` — detect embedded git repos
- `find . -name ".git" -not -path "./.git" -type d 2>/dev/null` — secondary check for nested .git directories

Flag for the user:
- Any embedded repos (must be removed or converted to submodules before committing)
- Files that look like secrets (`.env`, `*credentials*`, `*.key`, `*.pem`)
- Large binaries (PDFs, model weights, datasets) — particularly anything under `backend/app/providers/rag/corpus/` per CLAUDE.md
- Compiled artifacts (`__pycache__/`, `*.pyc`, `.DS_Store`, `build/`, `DerivedData/`) that should be in `.gitignore`

## Step 3 — Summarize changes

Run `git log <previous-phase-commit>..HEAD --oneline` and `git diff <previous-phase-commit>..HEAD --stat` to see everything in this phase. If a previous-phase commit isn't obvious, ask the user which commit marks the start of this phase.

Produce a concise summary:
- **What shipped** — bullet list of features/endpoints/models added or changed
- **Schema changes** — any Alembic migrations created (list filenames)
- **New providers/services** — anything added under `providers/` or `services/`
- **iOS surfaces** — new views, view models, or models on the Swift side
- **Open TODOs** — search the diff for `TODO`, `FIXME`, `XXX` markers introduced in this phase

## Step 4 — Draft next-phase plan

Read the next phase's section in `CLAUDE.md` (e.g., if Phase 3 is complete, read **Phase 4 — AI Integration** plus any phase-specific detail section).

Draft a short kickoff plan covering:
- **Pre-work** — anything from this phase that needs to settle first (migrations to verify, tests to backfill, docs to update in `calorie_tracker_architecture.md`)
- **First slice** — the smallest first PR for the next phase (one endpoint or one screen, not the whole phase)
- **Risks/unknowns** — list anything the user should decide before starting (e.g., model selection, prompt format, eval framework choice)
- **Reference docs** — point to the relevant section of `CLAUDE.md` and any related notes in `docs/`

Do not start implementing the next phase. End with: "Ready to commit + push, or want to adjust anything first?"

## Notes

- Do not run `git commit` or `git push` automatically — those require explicit user instruction per the project's workflow.
- Do not modify `CLAUDE.md` to mark a phase complete unless the user asks — they may want to do that as part of the commit.
- If any step fails (tests red, embedded repo found, etc.), stop and report rather than continuing through the checklist.
