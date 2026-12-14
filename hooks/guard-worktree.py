#!/usr/bin/env python3
# guard-worktree: a linked worktree belongs to the first session that edits or commits in it; while that
# session is active, no other session edits, commits, pushes, merges or re-runs the gates there.
import importlib.util
import json
import os
import re
import subprocess
import sys
import time

OWNER_FILE = "noclaf-owner"
STALE_SECONDS = int(os.environ.get("NOCLAF_OWNER_STALE", "3600"))
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
PKG_MANAGERS = {"npm", "pnpm", "yarn", "bun"}
TEST_TOOLS = {"vitest", "jest", "pytest"}
NOCLAF_GATES = {"verify", "deliver", "qa"}

_spec = importlib.util.spec_from_file_location(
    "guard_git", os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-git.py"))
gg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gg)


def worktree_of(path):
    """(top, gitdir) of the linked worktree holding `path`; None for a main checkout or no repo."""
    d = os.path.abspath(path)
    while not os.path.isdir(d):
        d = os.path.dirname(d)
    while True:
        dot = os.path.join(d, ".git")
        if os.path.isdir(dot):
            return None
        if os.path.isfile(dot):
            with open(dot, encoding="utf-8") as f:
                m = re.match(r"gitdir:\s*(.+)", f.read().strip())
            if not m:
                return None
            gitdir = m.group(1)
            return d, gitdir if os.path.isabs(gitdir) else os.path.normpath(os.path.join(d, gitdir))
        if os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def read_owner(gitdir):
    try:
        with open(os.path.join(gitdir, OWNER_FILE), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_owner(gitdir, session, now):
    with open(os.path.join(gitdir, OWNER_FILE), "w", encoding="utf-8") as f:
        json.dump({"session": session, "at": now}, f)


def decide(path, session, claim, now=None):
    """Error for `session` acting on `path`, or None. Claims a free worktree; refreshes the owner's clock."""
    wt = worktree_of(path)
    if not wt or not session:
        return None
    top, gitdir = wt
    now = now if now is not None else time.time()
    owner = read_owner(gitdir)
    mine = owner and owner.get("session") == session
    stale = owner and now - float(owner.get("at", 0)) > STALE_SECONDS
    if mine or (claim and (not owner or stale)):
        write_owner(gitdir, session, now)
        return None
    if not owner or stale:
        return None
    mins = int((now - float(owner.get("at", now))) // 60)
    return (f"o worktree {top} é da sessão {owner['session'][:8]} (ativa há {mins} min). Não refaça o trabalho "
            "dela: mande o que achou por SendMessage para essa sessão e espere o relatório. Se ela parou de vez, "
            f"só com o OK explícito do usuário: apague {os.path.join(gitdir, OWNER_FILE)}.")


def pr_worktree(seg, base):
    """Worktree path of the branch a `gh pr merge` targets (current branch when no argument)."""
    args = [a for a in seg[3:] if not a.startswith("-")]
    if not args:
        return base
    r = subprocess.run(["gh", "pr", "view", args[0], "--json", "headRefName", "-q", ".headRefName"],
                       cwd=base, capture_output=True, text=True)
    branch = r.stdout.strip()
    if r.returncode != 0 or not branch:
        return None
    lst = subprocess.run(["git", "-C", base, "worktree", "list", "--porcelain"], capture_output=True, text=True)
    path = None
    for line in lst.stdout.splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line == f"branch refs/heads/{branch}":
            return path
    return None


def is_test_run(seg):
    if any(os.path.basename(t) in TEST_TOOLS for t in seg):
        return True
    return seg[0] in PKG_MANAGERS and "test" in seg[1:3]


def bash_targets(cmd, cwd):
    """(path, claim) pairs a shell command acts on: commits claim; push, merge and gates only check."""
    flat, _ = gg.split_heredocs(cmd)
    base, env, out = cwd, {}, []
    for raw in gg.segments(flat):
        seg = gg.strip_prefix(raw)
        if gg.assign(raw, env) or not seg:
            continue
        if seg[0] == "cd" and len(seg) > 1:
            target = os.path.join(base, os.path.expanduser(gg.expand(seg[1], env)))
            base = target if "$" not in target else base
            continue
        g = gg.git_args(seg)
        if g and g[1]:
            where = os.path.join(base, gg.expand(g[0], env)) if g[0] else base
            if g[1][0] in ("commit", "push"):
                out.append((where, g[1][0] == "commit"))
        elif seg[:3] == ["gh", "pr", "merge"]:
            path = pr_worktree(seg, base)
            if path:
                out.append((path, False))
        elif seg[0] == "noclaf" and len(seg) > 1 and seg[1] in NOCLAF_GATES:
            project = next((seg[i + 1] for i, t in enumerate(seg[:-1]) if t == "--project"), None)
            out.append((os.path.join(base, project) if project else base, False))
        elif is_test_run(seg):
            out.append((base, False))
    return out


def targets(data):
    tool, inp = data.get("tool_name"), data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    if tool in EDIT_TOOLS:
        path = inp.get("file_path") or inp.get("notebook_path")
        return [(os.path.join(cwd, path), True)] if path else []
    if tool == "Bash":
        return bash_targets(inp.get("command") or "", cwd)
    return []


def check(data, scope=gg.in_scope, now=None):
    errs = []
    for path, claim in targets(data):
        wt = worktree_of(path)
        if wt and scope(wt[0]):
            err = decide(path, data.get("session_id"), claim, now)
            if err and err not in errs:
                errs.append(err)
    return errs


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    errs = check(data)
    if not errs:
        return 0
    print("guard-worktree: bloqueado:\n- " + "\n- ".join(errs), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
