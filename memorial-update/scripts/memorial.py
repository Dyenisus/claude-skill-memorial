#!/usr/bin/env python3
"""Deterministic helpers for memorial-update. All paths are under $HOME/Memorial.

Subcommands (run from inside the project folder):
  lookup                      -> "SLUG <slug>" / "UNREGISTERED" / "NO_REGISTRY" / "BAD_REGISTRY <err>"
  register <slug> [--force]   -> maps this project to <slug>; atomic write, portable ~/ keys.
                                 Refuses a corrupt registry unless --force (backs it up first).
  scaffold <slug>             -> creates projects/<slug>/{core,domains,ops,archive}; never overwrites.
  stamp [--no-git] <file>...  -> sets frontmatter last_verified=<today>, git_sha=<HEAD short sha>.
                                 Repo with 0 commits -> git_sha: none (automatic).
                                 Not a git repo      -> refused unless --no-git (then git_sha: none).
  caps <slug>                 -> line counts vs caps (INDEX 40, active 60, core/domains/ops 120).

Registry resolution order (resolve()): exact cwd -> git toplevel -> longest path prefix (at a
'/' boundary) -> git remote URL. memorial-recall has its own inline copy of this logic so it
can work standalone; if you change registry.json's structure, update both.
"""
import datetime, json, os, re, subprocess, sys, tempfile

HOME = os.path.expanduser("~")
ROOT = os.path.join(HOME, "Memorial")
REG = os.path.join(ROOT, "registry.json")
CAPS = {"INDEX.md": 40, "active.md": 60}
TIER2_CAP = 120
# Not capped: cold history (grep-only) and study material read only on explicit request.
UNCAPPED_DIRS = {"archive", "evo"}
# Verbatim source documents (e.g. a converted 42 subject): uncapped, never stamped/staleness-checked.
REFERENCE_DOCS = {"core/subject.md"}


def canon(p):
    return os.path.realpath(os.path.expanduser(p))


def portable(path):
    """Collapse a leading home dir to '~/' so the registry survives /home/x <-> /Users/x syncs."""
    for h in {canon(HOME), os.path.abspath(HOME)}:
        if path == h:
            return "~"
        if path.startswith(h.rstrip("/") + "/"):
            return "~/" + path[len(h.rstrip("/")) + 1:]
    return path


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def git_state():
    """'repo' (has commits) | 'empty' (git repo, 0 commits) | 'none' (not a git repo)."""
    if git("rev-parse", "--is-inside-work-tree") != "true":
        return "none"
    return "repo" if git("rev-parse", "--verify", "-q", "HEAD") else "empty"


def repo_root():
    top = git("rev-parse", "--show-toplevel")
    return canon(top) if top else canon(os.getcwd())


def is_remote(k):
    return "://" in k or re.match(r"^[\w.-]+@[\w.-]+:", k) is not None


def norm_remote(u):
    u = u.strip().rstrip("/")
    u = re.sub(r"\.git$", "", u)
    u = re.sub(r"^[a-z+]+://([^@/]+@)?", "", u)   # https://user@host/x -> host/x
    u = re.sub(r"^[\w.-]+@([\w.-]+):", r"\1/", u)  # git@host:x -> host/x
    return u.lower()


def load_registry():
    """Returns (dict, status) where status is 'ok' | 'missing' | 'bad:<err>'."""
    if not os.path.exists(REG):
        return {}, "missing"
    try:
        with open(REG) as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}, "bad:top-level JSON is not an object"
        return data, "ok"
    except ValueError as e:
        return {}, f"bad:{e}"


def atomic_write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".registry.", suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


def match_path(reg, path):
    entries = {canon(k): v for k, v in reg.items() if not is_remote(k)}
    if path in entries:
        return entries[path]
    best = None
    for k, v in entries.items():
        if path.startswith(k.rstrip("/") + "/") and (best is None or len(k) > len(best[0])):
            best = (k, v)
    return best[1] if best else None


def resolve(reg):
    """Single source of truth for cwd -> slug, used by lookup, register and stamp."""
    slug = match_path(reg, canon(os.getcwd())) or match_path(reg, repo_root())
    if slug:
        return slug
    url = git("remote", "get-url", "origin")
    if url:
        want = norm_remote(url)
        for k, v in reg.items():
            if is_remote(k) and norm_remote(k) == want:
                return v
    return None


def cmd_lookup(_):
    reg, st = load_registry()
    if st == "missing":
        print("NO_REGISTRY"); return
    if st.startswith("bad:"):
        print("BAD_REGISTRY", st[4:]); return
    slug = resolve(reg)
    print(f"SLUG {slug}" if slug else "UNREGISTERED")


def cmd_register(args):
    pos = [a for a in args if not a.startswith("--")]
    if not pos or not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", pos[0]):
        sys.exit("usage: register <slug> [--force]   (slug: lowercase letters, digits, . _ -)")
    slug, force = pos[0], "--force" in args
    reg, st = load_registry()
    if st.startswith("bad:"):
        if not force:
            print("BAD_REGISTRY", st[4:]); print("Refusing to overwrite. Ask the user, then rerun with --force (a .bak copy is kept).")
            sys.exit(2)
        bak = REG + ".bak-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        os.replace(REG, bak); print("BACKED_UP", bak)
        reg = {}
    path = repo_root()
    existing = resolve(reg)
    if existing and existing != slug:
        print(f"CONFLICT this project already maps to {existing}"); sys.exit(3)
    if slug in reg.values() and existing != slug:
        print(f"SLUG_TAKEN {slug} is used by another path"); sys.exit(4)
    # replace any spelling of the same path (abs, ~/, symlinked) with one portable key
    reg = {k: v for k, v in reg.items() if is_remote(k) or canon(k) != path}
    key = portable(path)
    reg[key] = slug
    atomic_write_json(REG, reg)
    print("REGISTERED", key, slug, "(created registry)" if st == "missing" else "")


def cmd_scaffold(args):
    slug = args[0]
    base = os.path.join(ROOT, "projects", slug)
    for d in ("core", "domains", "ops", "archive"):
        os.makedirs(os.path.join(base, d), exist_ok=True)
    existing = [os.path.relpath(os.path.join(dp, f), base) for dp, _, fs in os.walk(base) for f in fs]
    print("SCAFFOLDED", base)
    print("EXISTING_FILES", " ".join(sorted(existing)) or "(none)")


def project_dir():
    reg, st = load_registry()
    slug = resolve(reg) if st == "ok" else None
    return os.path.join(ROOT, "projects", slug) if slug else None


def cmd_stamp(args):
    """Paths may be absolute or relative to projects/<slug>/ (e.g. core/stack.md)."""
    no_git = "--no-git" in args
    files = [a for a in args if a != "--no-git"]
    if not files:
        sys.exit("usage: stamp [--no-git] <file>...")
    state = git_state()
    if state == "repo":
        sha = git("rev-parse", "--short", "HEAD")
    elif state == "empty":
        sha = "none"  # git repo without commits yet: legit, recall treats it as unverified
    elif no_git:
        sha = "none"
    else:
        sys.exit("stamp: not inside a git repo. If this project genuinely isn't under git, rerun with --no-git; "
                 "otherwise cd into the project's repo first.")
    today = datetime.date.today().isoformat()
    base = project_dir()
    for p in files:
        if not os.path.isabs(p):
            if not base:
                sys.exit(f"stamp: {p} is relative but this folder isn't registered; register first or pass an absolute path")
            p = os.path.join(base, p)
        if not os.path.realpath(p).startswith(os.path.realpath(ROOT) + os.sep):
            sys.exit(f"stamp: refusing to touch {p} (outside ~/Memorial)")
        txt = open(p).read() if os.path.exists(p) else ""
        m = re.match(r"---\n(.*?)\n---\n", txt, re.S)
        if m:
            body = m.group(1)
            body = re.sub(r"^last_verified:.*$", f"last_verified: {today}", body, flags=re.M)
            body = re.sub(r"^git_sha:.*$", f"git_sha: {sha}", body, flags=re.M)
            if "last_verified:" not in body: body = f"last_verified: {today}\n" + body
            if "git_sha:" not in body: body += f"\ngit_sha: {sha}"
            txt = f"---\n{body}\n---\n" + txt[m.end():]
        else:
            txt = f"---\nlast_verified: {today}\ngit_sha: {sha}\n---\n" + txt
        open(p, "w").write(txt)
        print("STAMPED", p, today, sha)


def cmd_caps(args):
    base = os.path.join(ROOT, "projects", args[0])
    over = False
    for dp, _, fs in os.walk(base):
        rel = os.path.relpath(dp, base)
        if rel.split(os.sep)[0] in UNCAPPED_DIRS:
            continue
        for f in sorted(fs):
            relf = os.path.normpath(os.path.join(rel, f))
            if relf in REFERENCE_DOCS:
                print(f"ref\t{sum(1 for _ in open(os.path.join(dp, f)))}/-\t{relf}")
                continue
            cap = CAPS.get(f) if rel == "." else TIER2_CAP
            if cap is None:
                continue
            n = sum(1 for _ in open(os.path.join(dp, f)))
            flag = "OVER" if n > cap else "ok"
            over |= n > cap
            print(f"{flag}\t{n}/{cap}\t{os.path.normpath(os.path.join(rel, f))}")
    sys.exit(1 if over else 0)


if __name__ == "__main__":
    cmds = {"lookup": cmd_lookup, "register": cmd_register, "scaffold": cmd_scaffold, "stamp": cmd_stamp, "caps": cmd_caps}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]](sys.argv[2:])
