# Memorial

A **low-token, local-first project memory system** for Claude Code, split into two companion skills (`memorial-recall` and `memorial-update`).

Memorial keeps persistent, structured context for all your coding projects outside your repositories in `~/Memorial/`. It runs entirely locally using Claude's built-in `Read`, `Write`, `Edit`, and `Bash` tools—no MCP servers, no vector databases, no external APIs, and no background token bloat.

## Why Memorial?

Hi! I built Memorial using Claude's own `skill-creator` skill so I could have a smart, low-token memory system that helps me work efficiently across projects.

Whether you're juggling a personal side project, a university assignment, or a 42 École project (with strict Norminette rules, allowed-function lists, and evaluation prep), long-lived coding sessions suffer from two opposite problems:

1. **Context amnesia:** Starting a new session means re-explaining your architecture, build commands, past bug fixes, and project constraints.
2. **Token bloat:** Dumping massive `CLAUDE.md` files or full project histories into every prompt burns context window and degrades reasoning quality.

Memorial solves this with a **pull, never push** architecture:

* **Tiny boot footprint (~750 tokens max):** At session start, Claude loads only `INDEX.md` (≤40 lines) and `active.md` (≤60 lines).
* **On-demand recall:** Deeper notes (`core/`, `domains/`, `ops/`) are only read when the current task matches a routing trigger in `INDEX.md`.
* **Cold storage stays cold:** Historical logs in `archive/` are never read whole—only searched via `rg` when needed.
* **Git-aware freshness:** Technical notes are stamped with `git_sha`. Before trusting a note, Claude runs `git diff --stat <sha>..HEAD -- <referenced_files>` to verify whether the underlying code actually changed.
* **Telegraphic format:** Notes are written for an LLM with a token budget—`Key: Value` bullets and `file:line` pointers instead of prose or copied code blocks.

## What This Is Not

* **Not an MCP server or daemon:** There is nothing running in the background and no external server to configure or maintain. Everything runs through Claude's native file tools and a small, zero-dependency Python helper script.
* **Not a vector database or RAG pipeline:** No embeddings, no chunking heuristics, and no cloud API calls. Context is retrieved deterministically via a small routing table and `rg` (ripgrep).
* **Not an automatic logger for every edit:** Memorial intentionally avoids writing on routine edits or mid-task churn. It only writes when you ask (`mem sync`, `mem log`) or when a real milestone, pitfall, or architectural decision lands.
* **Not a replacement for Git or human documentation:** Memory files are telegraphic hints for a future Claude session, not full documentation for humans. The code and Git history remain the source of truth.
* **Not stored inside your repositories:** All memory files live in `~/Memorial/`, keeping your project repos clean and free of AI-specific clutter.

## Architecture: Two Companion Skills

Splitting read and write responsibilities keeps recall fast, safe, and predictable:

| Skill | Role | Triggers |
| :--- | :--- | :--- |
| **`memorial-recall`** | **Read-only.** Resolves the current repo to a project slug, loads the Tier 0/1 boot pair, pulls Tier 2 notes on demand, greps Tier 3 archives, and checks `git_sha` staleness. | *"load context"*, *"where were we"*, *"resume"*, *"boot"*, *"what was I working on"*, or asking about past decisions/pitfalls. |
| **`memorial-update`** | **Write-only owner.** Initializes & registers projects, scaffolds folders, syncs `active.md`, compacts finished work into `archive/`, logs pitfalls/ADRs, and stamps `git_sha` metadata. | `mem init`, `mem sync`, `mem log pitfall`, `mem log adr`, *"save state"*, *"checkpoint"*, *"log this pitfall"*, *"record this decision"*. |

> **Note:** Triggers like `mem init`, `mem sync`, and `mem log` are plain-word triggers—not slash commands.

## Memory Layout & Token Caps

All memory lives outside your Git repositories in `~/Memorial/`:

```text
~/Memorial/
├── registry.json               # Maps canonical repo paths (or git remotes) -> <slug>
├── global/                     # Shared ecosystem rules (e.g., 42-ecole.md, university.md)
└── projects/<slug>/
    ├── INDEX.md                # Tier 0 (≤40 lines)  — Header, summary, and routing table
    ├── active.md               # Tier 1 (≤60 lines)  — Current objective, blockers, next 3 steps
    ├── core/                   # Tier 2 (≤120 lines) — stack.md, architecture.md, decisions.md
    ├── domains/                # Tier 2 (≤120 lines) — Per-subsystem notes (<subsystem>.md)
    ├── ops/                    # Tier 2 (≤120 lines) — pitfalls.md, patterns.md
    ├── archive/                # Tier 3 (uncapped)   — Append-only YYYY-MM.md (grep only)
    └── evo/                    # Uncapped            — Evaluation/defense study material
```

### Special Files

* **`core/subject.md`**: Verbatim reference documents (such as a converted 42 project subject). Uncapped, never stamped, and skipped during staleness checks—Claude reads only the relevant sections on demand.
* **`global/*.md`**: Shared rules linked from `INDEX.md` (e.g., `global:42-ecole.md` or `global:university.md`). Loaded only when the current task touches those rules (such as writing C under Norminette constraints).

## Key Features

* **Zero External Dependencies:** Uses Python 3 standard library (`scripts/memorial.py`), `git`, `rg` (ripgrep), and Claude's native file tools.
* **Portable Cross-Machine Registry:** `registry.json` automatically collapses home directory prefixes to `~/` so syncing `~/Memorial` between Linux (`/home/user`) and macOS (`/Users/user`) works seamlessly.
* **Smart Project Resolution:** Matches the current working directory in order:
  1. Exact canonical `cwd` (symlinks resolved)
  2. Git repository root (`git rev-parse --show-toplevel`)
  3. Longest registered path prefix (at `/` boundaries)
  4. Git `origin` remote URL (normalized across SSH and HTTPS)
* **Safe & Atomic Writes:** `memorial.py` writes `registry.json` atomically, refuses to overwrite corrupt JSON without `--force` (creating a timestamped `.bak` first), and blocks `stamp` from touching files outside `~/Memorial`.
* **Works with Non-Git Projects:** Supports unversioned folders (e.g., coursework notes or scripts) via `stamp --no-git` and handles fresh Git repos with zero commits (`git_sha: none`).

## Repository Structure

```text
.
├── README.md
├── memorial-recall/
│   └── SKILL.md
└── memorial-update/
    ├── SKILL.md
    ├── scripts/
    │   └── memorial.py         # Deterministic CLI helper (lookup, register, scaffold, stamp, caps)
    └── tests/
        └── test_memorial.py    # Unit tests (uses isolated temp HOME dirs)
```

## Installation

1. **Clone the repository:**

   ```bash
   git clone https://github.com/<your-username>/<repo-name>.git ~/claude-memorial
   ```

2. **Link (or copy) both skills into your Claude skills directory:**

   ```bash
   mkdir -p ~/.claude/skills
   ln -s ~/claude-memorial/memorial-recall ~/.claude/skills/memorial-recall
   ln -s ~/claude-memorial/memorial-update ~/.claude/skills/memorial-update
   ```

   *(Keeping `memorial-recall` and `memorial-update` as sibling directories ensures the test suite can verify compatibility between `memorial.py` and `memorial-recall`'s inline lookup snippet.)*

3. **Verify the installation by running the test suite:**

   ```bash
   python3 -I memorial-update/tests/test_memorial.py
   ```

   Tests run in isolated temporary `HOME` directories and never touch your real `~/Memorial`.

## Quick Start

### 1. Initialize a project

Open Claude Code inside any project directory and say:

> `mem init`

Claude inspects your repo cheaply (README, build file, top-level tree), registers it in `~/Memorial/registry.json`, scaffolds the project folder, and creates `INDEX.md`, `active.md`, `core/stack.md`, and `ops/pitfalls.md`.

### 2. Resume in a future session

Start a new Claude Code session in the same repo and say:

> *"where were we?"* or *"load context"*

`memorial-recall` resolves the repo, loads `INDEX.md` + `active.md` (~750 tokens), and summarizes your active objective, blockers, and next steps.

### 3. Checkpoint & compact

After finishing a feature, milestone, or 42 exercise:

> `mem sync`

Claude updates `active.md`, moves completed items to `archive/YYYY-MM.md` if approaching the 60-line cap, updates any changed Tier 2 notes with fresh `git_sha` stamps, and verifies all line caps.

### 4. Log a pitfall or decision

When you solve a tricky bug or make an architectural choice:

> `mem log pitfall` — appends a `Symptom / Root Cause / Fix (file:line)` entry to `ops/pitfalls.md`.
> `mem log adr` — appends a one-line Architecture Decision Record to `core/decisions.md`.

## Helper CLI (`memorial.py`)

`memorial-update` invokes `scripts/memorial.py` for deterministic operations so Claude never hand-edits JSON or frontmatter:

```bash
python3 memorial-update/scripts/memorial.py lookup
python3 memorial-update/scripts/memorial.py register <slug> [--force]
python3 memorial-update/scripts/memorial.py scaffold <slug>
python3 memorial-update/scripts/memorial.py stamp [--no-git] <file>...
python3 memorial-update/scripts/memorial.py caps <slug>
```

## License

MIT