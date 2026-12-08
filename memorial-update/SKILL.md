---
name: memorial-update
description: Write side of the ~/Memorial project-memory system (companion to the read-only memorial-recall). Initializes and registers a project, scaffolds INDEX.md / active.md / core / ops files, syncs and checkpoints active.md, compacts finished work into archive/, logs pitfalls and architecture decisions, and refreshes git_sha / last_verified metadata. Use whenever the user says "mem init" / "init mem", "mem sync" / "sync mem", "mem log" / "log mem", "initialize memory for this project", "save state", "save project context", "checkpoint", "log this pitfall", "record this decision", "remember this for next time", or when a hard-won debugging fix or architectural decision just landed and is worth keeping — even if Memorial isn't named. Not for simply reading/loading context (that's memorial-recall).
---

# memorial-update

Triggers are plain words, matched case-insensitively with a space or hyphen: `mem init` (A), `mem sync` (B), `mem log pitfall|adr` (C), or any natural-language equivalent. They are not slash commands (a leading slash gives "Unknown command"), so never write them with one, in chat or in memory files.

Owns every write to `~/Memorial/`. `memorial-recall` only reads, and it depends on what you write here being small, well-routed and correctly stamped — so the rules below exist to keep recall cheap and trustworthy, not for tidiness.

Layout and caps (identical to what recall expects):

```
~/Memorial/registry.json                 {"<canonical abs repo path>": "<slug>"}
~/Memorial/global/                        shared ecosystem rules (read-mostly; edit only if asked)
~/Memorial/projects/<slug>/INDEX.md       ≤40 lines   header + summary + routing
                         /active.md       ≤60 lines   objective, blockers, next 3 steps
                         /core/*.md       ≤120 lines  architecture, stack, decisions
                         /domains/*.md    ≤120 lines  one per subsystem
                         /ops/*.md        ≤120 lines  pitfalls, patterns
                         /archive/YYYY-MM.md          1-line dated entries, append-only
                         /evo/            uncapped    evaluation/defense study material (written by workflow skills)
```
`core/subject.md` is a verbatim reference doc (e.g. a converted 42 subject): no line cap, no frontmatter, never stamped. Don't compact or rewrite it; other skills own its content.

Helper script (use it instead of hand-editing JSON or frontmatter):
`python3 <skill-dir>/scripts/memorial.py {lookup | register <slug> [--force] | scaffold <slug> | stamp <file>... | caps <slug>}` — always run from inside the repo (that's where `stamp` gets `git_sha`). `stamp` takes paths relative to the project folder (`core/stack.md`) or absolute ones; write the file first, then stamp it. In a git repo with no commits yet it writes `git_sha: none` automatically. Outside git it refuses — that usually means you're in the wrong directory; if the project genuinely isn't versioned (coursework notes, a scripts folder), rerun with `stamp --no-git …`. Tests: `python3 -I <skill-dir>/tests/test_memorial.py`.

## When to write

Write churn is expensive: every extra line is read at every future boot. Write only when:
- the user asks (`mem init`, `mem sync`, `mem log …`, "save state", "checkpoint", "log this"), or
- a milestone just finished (feature done, exercise done, task in active.md completed), or
- a non-obvious debugging dead-end was just resolved, or an architectural decision was just made.

In the cases after the first, which the user didn't explicitly request, write the entry and say so in one line ("Logged pitfall: heredoc fd leak → ops/pitfalls.md") so they can object. Never write on routine edits, mid-task, or "just in case".

## How to write

- **Always** create and modify Memorial `.md` files with the native `Write` and `Edit` tools, so trace audits see them.
- **Never** use shell redirections (`cat <<EOF`, `echo >`, `tee`), `sed -i`, or inline Python writers for them, including one-line appends to `archive/` or `pitfalls.md` (Read, then `Edit`).
- Exception: `memorial.py` writes the registry, scaffold folders and frontmatter stamps itself. Otherwise Bash is for that script and read-only inspection.

## Writing style (all memory files)

Telegraphic. The reader is a future Claude with a token budget, not a human reading prose.
- `Key: Value` bullets and fragments. No intros, no "we decided to…", no recap of the conversation.
- Point, don't paste: `src/exec/pipeline.c:42-80`, relative to repo root. No code blocks copied from source — they go stale and burn tokens; the pointer lets recall check freshness.
- Every `core/` and `domains/` note must name the repo paths it describes (as pointers). Recall's staleness check runs `git diff <git_sha>..HEAD -- <those paths>`; a note with no paths can't be verified.

## A. Initialize — `mem init`, "initialize memory for this project"

1. `memorial.py lookup`.
   - `SLUG x` → already registered. Say so; offer `mem sync` instead. Don't re-scaffold.
   - `BAD_REGISTRY` → show the error and ask before touching it. Only after the user agrees, `register <slug> --force` (it keeps a timestamped `.bak`).
   - `NO_REGISTRY` / `UNREGISTERED` → continue.
2. **Slug:** derive from the repo folder name, lowercased, `[a-z0-9._-]`. If it's generic (`src`, `project`, `test`) or already taken, ask. Then `memorial.py register <slug>` — it resolves symlinks, stores paths under your home as `~/…` so the registry still matches if `~/Memorial` is synced between machines (`/home/x` ↔ `/Users/x`), writes atomically, and refuses on path, slug or git-remote conflicts. Non-git folders are fine to register (the folder itself is the key).
3. `memorial.py scaffold <slug>` — creates the folders, never overwrites. If it reports existing files, keep them and only fill the gaps.
4. **Learn the repo cheaply** before writing: README, build file (Makefile / package.json / pyproject / Cargo.toml), top-level tree (`git ls-files | head -50`). Infer `context_type` (e.g. `42 ecole` from a Norminette-style C repo or subject PDF, `University`, `Personal`, `Work`); if unsure, ask one short question covering type and the one-line Note together.
5. Write files:

**INDEX.md**
```
# <slug> | <context_type>
Note: <1-line scope or ecosystem constraint>
Links: skill:<name> (<trigger>) | global:<file.md>

## System Summary
<≤3 lines: entry points, stack, how it runs>

## Memory Routing
- Modifying build/test setup -> `core/stack.md`
- Debugging errors or test failures -> `ops/pitfalls.md`
- Changing system boundaries or architecture -> `core/architecture.md`
- Why was X chosen / past decisions -> `core/decisions.md`
- Past bugs / history -> rg `archive/`
```
Omit `Links:` entirely if nothing applies. Only link a `global:` file that exists in `~/Memorial/global/` (list it) and a `skill:` that's actually installed or the user named. Only add routing rows for files that exist.

**active.md**
```
# Active
Objective: <current goal>
Blockers: <none | list>
Last Verification: <optional; one line written by a test phase, e.g. 42-project-workflow>
Next:
1. …
2. …
3. …
Done (since last archive):
- …
```

**core/stack.md** — stamp it (`memorial.py stamp core/stack.md` gives frontmatter with today + HEAD sha), then: `Build:`, `Run:`, `Test:`, `Runtime:`, `Env:` bullets with file pointers (e.g. `Build: make (Makefile:1-30)`).

**ops/pitfalls.md** — header `# Pitfalls` plus one line: `Format: Symptom / Root Cause / Fix (file pointer)`. No fake entries.

Don't create `architecture.md`, `decisions.md`, or `domains/` files at init unless there's real content — empty files add routing noise.

6. `memorial.py caps <slug>`, then report in ≤3 lines: slug, files created.

## B. Sync & compact — `mem sync`, "save state", "checkpoint"

1. `memorial.py lookup`. Not registered → offer init; don't create anything silently.
2. Read current `active.md` (and INDEX.md if you'll touch routing). Gather what changed this session: conversation, `git log --oneline <last sha>..HEAD`, `git status --short`.
3. **Rewrite `active.md`**: current objective, blockers, next 3 steps, and completed sub-tasks under `Done`.
4. **Compact** when `active.md` would exceed 60 lines — or whenever a whole objective is finished: move each completed item to `archive/YYYY-MM.md` (current month, append, create if missing) as one line
   `[YYYY-MM-DD] Completed <thing> — <key detail / file pointer>`
   and remove it from active.md. Archive lines are what recall greps for "how did we fix X" — put the searchable nouns (error names, function names) in them.
5. **Tier 2 updates**, only for things that actually changed:
   - architecture / module boundaries changed → edit `core/architecture.md`
   - build/runtime changed → `core/stack.md`
   - new subsystem knowledge → `domains/<subsystem>.md` (create if needed)
   After editing any `core/` or `domains/` file, `memorial.py stamp <file>`. Don't stamp files you didn't re-verify — the stamp is a promise to recall that the note matches the code at that sha.
6. **Routing:** any newly created Tier 2 file gets a row in INDEX.md's `## Memory Routing` in the same `- <trigger> -> \`<file>\`` form. Keep INDEX ≤40 lines.
7. `memorial.py caps <slug>`. Any `OVER` → tighten (merge bullets, move history to archive) until clean. Report in 1–2 lines what was written.

**Quick checkpoint** (after one finished exercise or milestone, or when a workflow skill hands you a `Last Verification:` line): read `active.md`, add one `Done` line for that item (`- ex00 Bureaucrat done (builds, tests pass)`), refresh `Objective`/`Blockers`/`Next`, then `caps`. Skip steps 4–6 unless a cap is hit or a Tier 2 fact changed. One `Done` line per exercise; never skip the early ones or merge them into "ex00-ex03 done".

**`Last Verification:`** is machine-relevant: keep at most one, replace it only with a newer one from a real test run, and carry it over verbatim on every rewrite of `active.md`. Omit it if there has been no run. Never edit its results by hand.

## C. Log — `mem log pitfall`, `mem log adr`, "log this", "record this decision"

**Pitfall** → append to `ops/pitfalls.md`:
```
- Symptom: <error text or behavior>
  Root Cause: <why>
  Fix: <what changed> (`src/file.c:12-30`)
```
Only for fixes that took real trial-and-error or would surprise someone; skip typos. Check for an existing entry on the same symptom first (`rg -i`) and update it instead of duplicating.

**ADR** → append one line to `core/decisions.md` (create with a `# Decisions` header if missing, and add its routing row):
`[YYYY-MM-DD] Decision: <X> | Why: <Y> | Alternative Rejected: <Z>`

Then `caps`; if over 120 lines, move the oldest entries to `archive/YYYY-MM.md` (they remain greppable).

## Safety

- Registry: always via `memorial.py register` — it loads existing JSON, canonicalizes keys, writes atomically, and stops on corrupt JSON or slug/path conflicts. Never hand-edit or overwrite it.
- Never delete memory files or archive entries; compaction moves, it doesn't drop.
- Don't write inside the repo; Memorial lives in `~/Memorial`.
- Don't edit `~/Memorial/global/` unless the user asks — it's shared across projects.
