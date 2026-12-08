---
name: memorial-recall
description: Read-only recall of per-project memory stored in ~/Memorial/ — resolves the current repo to a project slug, loads the tiny INDEX.md + active.md boot pair, and pulls deeper notes (architecture, stack, pitfalls, decisions, subsystem docs, archive) only on demand. Use this at the start of a coding session, whenever the user says things like "load context", "where were we", "resume", "what was I working on", "boot", "recall the project", or asks about past decisions, known pitfalls, prior bug fixes, or project conventions — even if they don't mention Memorial by name. Recall only; writing, syncing, compacting and init are memorial-update's job.
---

# memorial-recall

`mem init`, `mem sync` and `mem log` below are plain-word triggers for memorial-update. Never suggest them, or any `42 …` trigger, with a leading slash ("Unknown command"), even if an older note is written that way.

Project memory lives outside repos in `~/Memorial/`. The whole point of this layout is **pull, never push**: load the smallest thing that answers the need, and leave everything else on disk. Every extra file read costs tokens for the rest of the session, so treat reads as a budget.

```
~/Memorial/
├── registry.json            # {"/abs/path/to/repo": "<slug>"}
├── global/                  # shared ecosystem rules (42-ecole.md, university.md, ...)
└── projects/<slug>/
    ├── INDEX.md             # Tier 0: header + summary + routing table (≤40 lines)
    ├── active.md            # Tier 1: current task, blockers, next steps (≤60 lines)
    ├── core/                # Tier 2 stable: architecture.md, stack.md, decisions.md
    ├── domains/             # Tier 2 scoped: <subsystem>.md
    ├── ops/                 # Tier 2 behavioral: pitfalls.md, patterns.md
    ├── archive/             # Tier 3 cold: YYYY-MM.md — grep only
    └── evo/                 # study material (defense.md, eval-qa.md) — only when the user is preparing an evaluation
```
`core/subject.md`, if present, is a verbatim source doc (no frontmatter): treat it as authoritative for scope, skip the staleness check, and read only the section you need (`rg -n '^## '` first) — it can be long.

## 1. Boot (Tier 0 + Tier 1)

1. **Resolve the slug.** Read `~/Memorial/registry.json` and look up the current working directory. Registry keys may be written as `~/dev/minishell`, `/home/user/dev/minishell`, or a path through a symlink, and your cwd may be a symlink too — so compare canonical paths, never raw strings. Normalize both sides the same way:
   ```bash
   python3 -c 'import json,os;p=os.path.expanduser("~/Memorial/registry.json");cwd=os.path.realpath(os.getcwd())
try: reg=json.load(open(p))
except FileNotFoundError: print("NO_REGISTRY");raise SystemExit
except ValueError as e: print("BAD_REGISTRY",e);raise SystemExit
print("\n".join(f"{os.path.realpath(os.path.expanduser(k))}\t{v}" for k,v in reg.items() if "://" not in k and "@" not in k));print("CWD",cwd)'
   ```
   - `NO_REGISTRY` → Memorial isn't set up on this machine yet. Say so in one line (`memorial-update` initializes it via `mem init`) and carry on with the user's request without memory.
   - `BAD_REGISTRY` → the file exists but isn't valid JSON. Tell the user briefly, including the parse error, and don't guess a slug.
   (or `realpath "$PWD"` plus expanding `~` → `$HOME` and `realpath` on each key). Then match in this order on the canonical forms: exact cwd → git toplevel (`git rev-parse --show-toplevel`, also realpath'd) → longest registered path that is a prefix of cwd (at a `/` boundary, so `/dev/mini` doesn't match `/dev/minishell`) → git remote URL (`git remote get-url origin`) if any registry keys are remotes — compare as `host/owner/repo`, ignoring scheme, `user@`, `:` vs `/`, and a trailing `.git` (so `git@github.com:a/b.git` matches `https://github.com/a/b`). (This mirrors `resolve()` in memorial-update's `scripts/memorial.py`; registry keys may be `~/…`, absolute, or git remote URLs — keep the two in sync if the registry format changes.) Don't `ls`/`find` through `~/Memorial/projects/` to guess — a wrong guess loads the wrong project's context, which is worse than none.
   - No match → tell the user in one line that this repo isn't registered in Memorial, mention that `memorial-update` (`mem init`) can register it, and carry on with their actual request without memory. Don't load another project's notes as a fallback.
2. **Read only the boot pair:** `projects/<slug>/INDEX.md` and `projects/<slug>/active.md`. Keep the combined load under ~750 tokens; if a file is far over its line cap, read just its top portion and mention it needs compaction.
3. **Interpret the INDEX header:**
   ```
   # <slug> | <context_type>
   Note: <scope / constraints>
   Links: skill:<name> (<trigger>) | global:<file.md>
   ```
   - `context_type` + `Note:` set your posture for the session. E.g. "42 ecole" means strict Norminette and allowed-function limits — don't suggest forbidden libc calls; "Personal" prototypes can move faster.
   - `global:<file.md>` → read `~/Memorial/global/<file.md>` only when the current request actually touches those rules (e.g. writing C for a 42 project), not just because it's listed. Corollary: if you're about to tell the user what the ecosystem allows or forbids ("X is on the allowed-function list", "Norminette permits Y"), read the global file first rather than stating it from general knowledge — these rules are project-specific and a confident wrong claim costs the user a failed evaluation.
   - `skill:<name> (<trigger>)` → when the trigger condition is met during the session, invoke or suggest that skill.
   - `Links:` line absent → nothing external applies.
4. **Acknowledge in 1–2 lines.** Don't paste file contents back; the user wrote them. Example:
   > Loaded context for `minishell` (42 ecole). Active task: parsing pipe redirections.

   If the user explicitly asked "where were we?" / "what's next?", the answer *is* the content of `active.md`, so a compact summary of the task, blocker and next steps is fine. Otherwise keep the acknowledgment to the two lines and get on with their request.

## 2. On-demand recall (Tier 2)

Don't preload `core/`, `domains/`, `ops/`, or `archive/`. When the user's request matches an entry in INDEX.md's routing section (`## Memory Routing` bullets like `- <trigger> -> \`<file>\``, or an older table), read the 0–2 files it points to. Prefer the routing table's own triggers; these are the usual defaults:

| User intent | Read |
|---|---|
| Debugging, test failures, build errors | `ops/pitfalls.md`, maybe `core/stack.md` |
| Refactoring, changing module boundaries | `core/architecture.md` or `ops/patterns.md` |
| Work inside a specific subsystem | `domains/<subsystem>.md` |
| "Why did we do X?" | `core/decisions.md` (grep first if large) |

If no file plausibly helps, read nothing — that's the correct outcome for many requests.

## 3. Cold storage (Tier 3)

Never read whole `archive/` files. Search instead:

```bash
rg -n -i "<keyword>" ~/Memorial/projects/<slug>/archive/ ~/Memorial/projects/<slug>/core/decisions.md
```

Then read only the matching lines with a few lines of context (`rg -C 3`). Good for "how did we fix X last time" and historical decisions.

## 4. Staleness check

`core/` and `domains/` files start with:
```
---
last_verified: YYYY-MM-DD
git_sha: <short_sha>
---
```
A sha that differs from HEAD is normal and **not** by itself a reason to distrust the note — commits to tests, docs, or other subsystems don't invalidate it. What matters is whether the code *this note describes* changed:

1. List the repo paths the note references — notes written by `memorial-update` carry file pointers like `src/exec.c:42-80`; strip the line ranges (e.g. `src/lexer.c src/parser.c src/exec.c`).
2. Run `git diff --stat <git_sha>..HEAD -- <those paths>`.
3. Decide:
   - **Empty diff** → the note is fresh. Use it without comment, even if HEAD is 100 commits ahead.
   - **Referenced files changed** → stale. Say so in one line ("architecture.md last verified at a1b2c3d; src/parser.c has changed since — checking against current code") and verify the relevant claims against the live code before relying on them.
   - **`git_sha: none`** (written when the project had no commits yet or isn't under git), **sha unknown to git** (`git cat-file -e <sha>` fails — rebased, shallow clone), or **no referenced paths you can identify** → treat as unverified: mention it briefly and spot-check the claims you're about to use.

Memory is a hint; the code is the truth — but don't spend reads re-verifying a note the diff shows is untouched.

## 5. Boundaries

This skill only reads. Updating `active.md`, writing new notes, compacting into `archive/`, and scaffolding new project folders belong to `memorial-update` (`mem init`, `mem sync`, `mem log`) — if the user asks for those, hand off to that skill rather than editing Memorial files yourself.
