import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

HOOK = pathlib.Path(__file__).resolve().parent.parent / "guard-worktree.py"
spec = importlib.util.spec_from_file_location("guard_worktree", HOOK)
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = os.path.realpath(self.tmp.name)
        self.repo = os.path.join(root, "app")
        os.mkdir(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "init")
        self.wt = os.path.join(root, "app.worktrees", "NOS-1-x")
        git(self.repo, "worktree", "add", "-q", "-b", "feature/NOS-1-x", self.wt)

    def tearDown(self):
        self.tmp.cleanup()

    def run_hook(self, session, tool, now=1000, cwd=None, **inp):
        data = {"session_id": session, "tool_name": tool, "tool_input": inp, "cwd": cwd or self.wt}
        return w.check(data, scope=lambda _p: True, now=now)


class Owner(Base):
    def test_first_edit_claims_and_other_session_is_blocked(self):
        self.assertEqual(self.run_hook("impl", "Edit", file_path=os.path.join(self.wt, "a.ts")), [])
        errs = self.run_hook("orch", "Write", file_path=os.path.join(self.wt, "b.ts"))
        self.assertEqual(len(errs), 1)
        self.assertIn("impl", errs[0])
        self.assertIn("SendMessage", errs[0])
        self.assertEqual(self.run_hook("impl", "Edit", file_path=os.path.join(self.wt, "c.ts")), [])

    def test_main_checkout_is_never_claimed(self):
        self.assertEqual(self.run_hook("a", "Edit", file_path=os.path.join(self.repo, "a.ts")), [])
        self.assertEqual(self.run_hook("b", "Edit", file_path=os.path.join(self.repo, "a.ts")), [])

    def test_new_file_in_new_folder_resolves_to_the_worktree(self):
        self.run_hook("impl", "Write", file_path=os.path.join(self.wt, "src/new/dir/a.ts"))
        self.assertTrue(self.run_hook("orch", "Write", file_path=os.path.join(self.wt, "src/x.ts")))

    def test_gates_and_tests_in_someone_elses_worktree_are_blocked_but_do_not_claim(self):
        self.assertEqual(self.run_hook("orch", "Bash", command="npm test"), [])
        self.assertEqual(self.run_hook("impl", "Bash", command='git commit -m "feat: a" -m "Faz a."'), [])
        for cmd in ["npm test", "bun test src", "mise exec node@22 -- npx vitest run", "noclaf verify",
                    "noclaf deliver --title x", "git push -u origin HEAD", 'git commit -m "x"',
                    f"cd {self.repo} && noclaf qa s.mjs --project {self.wt}"]:
            self.assertTrue(self.run_hook("orch", "Bash", command=cmd, cwd=self.wt if "cd " not in cmd else self.repo),
                            cmd)

    def test_reading_is_free(self):
        self.run_hook("impl", "Edit", file_path=os.path.join(self.wt, "a.ts"))
        for cmd in ["git diff", "git log --oneline", "cat a.ts", "ls"]:
            self.assertEqual(self.run_hook("orch", "Bash", command=cmd), [], cmd)

    def test_idle_owner_can_be_taken_over_by_an_edit(self):
        self.run_hook("impl", "Edit", now=0, file_path=os.path.join(self.wt, "a.ts"))
        later = w.STALE_SECONDS + 1
        self.assertEqual(self.run_hook("orch", "Bash", now=later, command="npm test"), [])
        self.assertEqual(self.run_hook("orch", "Edit", now=later, file_path=os.path.join(self.wt, "a.ts")), [])
        self.assertTrue(self.run_hook("impl", "Edit", now=later + 1, file_path=os.path.join(self.wt, "a.ts")))

    def test_without_session_id_nothing_is_checked(self):
        self.run_hook("impl", "Edit", file_path=os.path.join(self.wt, "a.ts"))
        self.assertEqual(self.run_hook(None, "Edit", file_path=os.path.join(self.wt, "a.ts")), [])


class Main(Base):
    def test_exit_code_and_message(self):
        self.run_hook("impl", "Edit", now=time.time(), file_path=os.path.join(self.wt, "a.ts"))
        data = {"session_id": "orch", "tool_name": "Edit", "tool_input": {"file_path": os.path.join(self.wt, "a.ts")},
                "cwd": self.wt}
        env = {**os.environ, "NOCLAF_GUARD_ORGS": "nobody"}
        git(self.wt, "remote", "add", "origin", "git@github.com:Falcao-Tech/x.git")
        r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(data), capture_output=True, text=True,
                           env={**env, "NOCLAF_GUARD_ORGS": "Falcao-Tech"})
        self.assertEqual(r.returncode, 2)
        self.assertIn("guard-worktree", r.stderr)
        r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(data), capture_output=True, text=True,
                           env=env)
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
