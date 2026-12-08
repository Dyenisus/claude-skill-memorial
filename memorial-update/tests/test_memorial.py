#!/usr/bin/env python3
"""Edge-case tests for scripts/memorial.py (and its compatibility with memorial-recall's inline lookup).
Run: python3 -I tests/test_memorial.py   — uses throwaway HOMEs under a temp dir; never touches the real ~/Memorial.
"""
import json, os, re, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "memorial.py")
RECALL_SKILL = os.path.join(HERE, "..", "..", "memorial-recall", "SKILL.md")


def run(cwd, home, *args):
    env = {**os.environ, "HOME": home, "GIT_CONFIG_GLOBAL": "/dev/null"}
    r = subprocess.run([sys.executable, "-I", SCRIPT, *args], cwd=cwd, env=env, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def sh(cwd, *cmd):
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


def recall_lookup(cwd, home):
    """Run memorial-recall's own inline resolver snippet, then match like the skill describes."""
    txt = open(RECALL_SKILL).read()
    code = re.search(r"python3 -c '(.*?)'\n", txt, re.S).group(1)
    out = subprocess.run([sys.executable, "-c", code], cwd=cwd, env={**os.environ, "HOME": home},
                         capture_output=True, text=True).stdout
    keys = dict(l.split("\t") for l in out.splitlines() if "\t" in l)
    cwdl = [l for l in out.splitlines() if l.startswith("CWD ")]
    return keys.get(cwdl[0][4:]) if cwdl else out.strip()


class T(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.home = os.path.join(self.t, "home", "alice")
        os.makedirs(self.home)

    def tearDown(self):
        shutil.rmtree(self.t)

    def repo(self, name, commits=1, git=True):
        p = os.path.join(self.home, "dev", name)
        os.makedirs(p)
        if git:
            sh(p, "git", "init", "-q")
            for i in range(commits):
                sh(p, "git", "commit", "-q", "--allow-empty", "-m", f"c{i}")
        return p

    def write(self, home, rel, text):
        p = os.path.join(home, "Memorial", rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(text)
        return p

    # --- 1. stamp: zero-commit repo vs non-git folder --------------------------------------
    def test_stamp_zero_commit_repo_writes_none(self):
        p = self.repo("fresh", commits=0)
        self.assertEqual(run(p, self.home, "register", "fresh")[0], 0)
        f = self.write(self.home, "projects/fresh/core/stack.md", "Build: make\n")
        rc, out = run(p, self.home, "stamp", "core/stack.md")
        self.assertEqual(rc, 0, out)
        self.assertIn("git_sha: none", open(f).read())

    def test_stamp_non_git_refused_by_default(self):
        p = self.repo("notes", git=False)
        run(p, self.home, "register", "notes")
        f = self.write(self.home, "projects/notes/core/stack.md", "x\n")
        rc, out = run(p, self.home, "stamp", "core/stack.md")
        self.assertNotEqual(rc, 0)
        self.assertIn("--no-git", out)
        self.assertNotIn("git_sha", open(f).read())

    def test_stamp_non_git_allowed_with_flag(self):
        p = self.repo("notes", git=False)
        run(p, self.home, "register", "notes")
        f = self.write(self.home, "projects/notes/core/stack.md", "x\n")
        rc, out = run(p, self.home, "stamp", "--no-git", "core/stack.md")
        self.assertEqual(rc, 0, out)
        self.assertIn("git_sha: none", open(f).read())

    def test_stamp_wrong_dir_relative_path_refused(self):
        p = self.repo("proj")
        run(p, self.home, "register", "proj")
        self.write(self.home, "projects/proj/core/stack.md", "x\n")
        other = self.repo("other")  # unregistered git repo = "wrong directory"
        rc, out = run(other, self.home, "stamp", "core/stack.md")
        self.assertNotEqual(rc, 0)
        self.assertIn("isn't registered", out)

    def test_stamp_real_sha_and_idempotent(self):
        p = self.repo("proj")
        run(p, self.home, "register", "proj")
        f = self.write(self.home, "projects/proj/core/stack.md", "x\n")
        run(p, self.home, "stamp", "core/stack.md"); run(p, self.home, "stamp", "core/stack.md")
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=p, capture_output=True, text=True).stdout.strip()
        txt = open(f).read()
        self.assertEqual(txt.count("git_sha:"), 1)
        self.assertIn(f"git_sha: {sha}", txt)

    def test_stamp_refuses_outside_memorial(self):
        p = self.repo("proj")
        run(p, self.home, "register", "proj")
        victim = os.path.join(self.t, "victim.md"); open(victim, "w").write("keep\n")
        rc, _ = run(p, self.home, "stamp", victim)
        self.assertNotEqual(rc, 0)
        self.assertEqual(open(victim).read(), "keep\n")

    def test_stamp_without_files_is_usage_error(self):
        for p in (self.repo("proj"), self.repo("notes", git=False)):
            for args in (("stamp",), ("stamp", "--no-git")):
                with self.subTest(cwd=p, args=args):
                    rc, out = run(p, self.home, *args)
                    self.assertNotEqual(rc, 0)
                    self.assertIn("usage: stamp [--no-git] <file>...", out)

    # --- 2. portable registry keys ------------------------------------------------------------
    def test_register_writes_tilde_key(self):
        p = self.repo("proj")
        run(p, self.home, "register", "proj")
        reg = json.load(open(os.path.join(self.home, "Memorial", "registry.json")))
        self.assertEqual(reg, {"~/dev/proj": "proj"})

    def test_registry_survives_move_to_other_home(self):
        p = self.repo("proj")
        run(p, self.home, "register", "proj")
        mac_home = os.path.join(self.t, "Users", "alice")          # simulate /Users/alice on macOS
        shutil.copytree(self.home, mac_home, symlinks=True)
        mp = os.path.join(mac_home, "dev", "proj")
        self.assertEqual(run(mp, mac_home, "lookup")[1], "SLUG proj")
        self.assertEqual(recall_lookup(mp, mac_home), "proj")        # memorial-recall agrees

    def test_register_dedupes_absolute_and_symlinked_spellings(self):
        p = self.repo("proj")
        link = os.path.join(self.t, "link"); os.symlink(p, link)
        self.write(self.home, "registry.json", json.dumps({p: "proj"}))
        rc, out = run(link, self.home, "register", "proj")
        self.assertEqual(rc, 0, out)
        reg = json.load(open(os.path.join(self.home, "Memorial", "registry.json")))
        self.assertEqual(reg, {"~/dev/proj": "proj"})

    def test_path_outside_home_kept_absolute(self):
        p = os.path.join(self.t, "srv", "proj"); os.makedirs(p)
        sh(p, "git", "init", "-q")
        run(p, self.home, "register", "srvproj")
        reg = json.load(open(os.path.join(self.home, "Memorial", "registry.json")))
        self.assertEqual(list(reg), [os.path.realpath(p)])

    # --- 3. remote-URL registrations share the same resolver -----------------------------------
    def test_remote_only_registration_lookup_and_stamp(self):
        p = self.repo("clone")
        sh(p, "git", "remote", "add", "origin", "https://github.com/alice/minishell.git")
        self.write(self.home, "registry.json", json.dumps({"git@github.com:alice/minishell.git": "minishell"}))
        f = self.write(self.home, "projects/minishell/core/stack.md", "x\n")
        self.assertEqual(run(p, self.home, "lookup")[1], "SLUG minishell")
        rc, out = run(p, self.home, "stamp", "core/stack.md")
        self.assertEqual(rc, 0, out)
        self.assertIn("git_sha:", open(f).read())

    def test_register_detects_remote_conflict(self):
        p = self.repo("clone")
        sh(p, "git", "remote", "add", "origin", "git@github.com:alice/minishell.git")
        self.write(self.home, "registry.json", json.dumps({"https://github.com/alice/minishell": "minishell"}))
        rc, out = run(p, self.home, "register", "other-name")
        self.assertEqual(rc, 3, out)

    # --- regressions --------------------------------------------------------------------------
    def test_corrupt_registry_untouched_without_force(self):
        p = self.repo("proj")
        f = self.write(self.home, "registry.json", '{"broken": ')
        rc, _ = run(p, self.home, "register", "proj")
        self.assertEqual(rc, 2)
        self.assertEqual(open(f).read(), '{"broken": ')

    def test_missing_registry(self):
        p = self.repo("proj")
        self.assertEqual(run(p, self.home, "lookup")[1], "NO_REGISTRY")
        self.assertEqual(recall_lookup(p, self.home), "NO_REGISTRY")

    def test_prefix_boundary(self):
        p = self.repo("minishell-v2")
        self.write(self.home, "registry.json", json.dumps({"~/dev/minishell": "minishell"}))
        self.assertEqual(run(p, self.home, "lookup")[1], "UNREGISTERED")

    def test_subdir_prefix_match(self):
        p = self.repo("proj")
        run(p, self.home, "register", "proj")
        sub = os.path.join(p, "src", "deep"); os.makedirs(sub)
        self.assertEqual(run(sub, self.home, "lookup")[1], "SLUG proj")


    def test_caps_exempts_reference_and_evo(self):
        p = self.repo("proj")
        run(p, self.home, "register", "proj")
        self.write(self.home, "projects/proj/INDEX.md", "x\n" * 10)
        self.write(self.home, "projects/proj/core/subject.md", "x\n" * 400)
        self.write(self.home, "projects/proj/evo/defense.md", "x\n" * 400)
        rc, out = run(p, self.home, "caps", "proj")
        self.assertEqual(rc, 0, out)
        self.assertIn("ref\t400/-\tcore/subject.md", out)
        self.write(self.home, "projects/proj/core/stack.md", "x\n" * 121)
        self.assertEqual(run(p, self.home, "caps", "proj")[0], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
