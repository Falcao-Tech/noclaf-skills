import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

HOOK = pathlib.Path(__file__).resolve().parent.parent / "guard-git.py"
spec = importlib.util.spec_from_file_location("guard_git", HOOK)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

PR_BODY = "\n".join(f"{s}\nn/a\n" for s in g.PR_SECTIONS)


def errors(cmd, cwd="/tmp"):
    return g.check_command(cmd, cwd, scope=lambda _p: True)


class Commit(unittest.TestCase):
    def test_good_commit(self):
        self.assertEqual(errors('git commit -m "feat: store bot questions" -m "Guarda as perguntas do bot no pedido."'), [])

    def test_heredoc_commit(self):
        cmd = "git commit -F - <<'EOF'\nfix: keep the business-day deadline\n\nO prazo padrão pula fim de semana e feriado.\nEOF"
        self.assertEqual(errors(cmd), [])

    def test_cat_heredoc_commit(self):
        cmd = 'git commit -m "$(cat <<\'EOF\'\nfeat(hr): add overtime chart\n\nMostra as horas extras por mês no RH.\nEOF\n)"'
        self.assertEqual(errors(cmd), [])

    def test_portuguese_title(self):
        errs = errors('git commit -m "feat: quadro com vários projetos (NOS-1335)" -m "Filtro no quadro."')
        self.assertTrue(any("português" in e for e in errs))

    def test_multiline_body_and_trailer(self):
        cmd = ("git commit -F - <<'EOF'\nfeat(hr): add overtime numbers\n\nPrimeira linha do corpo.\nSegunda linha.\n\n"
               "Claude-Session: https://claude.ai/code/session_1\nEOF")
        errs = errors(cmd)
        self.assertTrue(any("trailer" in e for e in errs))
        self.assertTrue(any("2 linhas" in e for e in errs))

    def test_english_body(self):
        errs = errors('git commit -m "feat(chat): weekly service score" -m "Managers see the score of the team for the week."')
        self.assertTrue(any("inglês" in e for e in errs))

    def test_missing_body_and_long_title(self):
        errs = errors('git commit -m "feat: ' + "x" * 80 + '"')
        self.assertTrue(any("80" in e for e in errs))
        self.assertTrue(any("corpo" in e for e in errs))

    def test_no_message_is_allowed(self):
        self.assertEqual(errors("git commit --no-edit"), [])
        self.assertEqual(errors('git commit -m "$msg"'), [])

    def test_title_language_edge_cases(self):
        english = ["revert: move AI subscriptions back to the Administração group",
                   'feat(marketing): Posts tab and "O que está funcionando" on Visão geral',
                   "fix: do not crash on a user with no role", "fix(ui): a … always holds two actions; one shows as itself"]
        portuguese = ["fix(agents): pergunta e resposta separadas e texto longo recolhido",
                      "fix: DOMOutputSpec vem do @tiptap/pm/model", "feat(v2): foco do teclado amarelo, nos componentes v2"]
        for t in english:
            self.assertEqual(g.check_title(t), [], t)
        for t in portuguese:
            self.assertTrue(g.check_title(t), t)

    def test_release_commit(self):
        self.assertEqual(errors('git commit -m "release v0.23.0"'), [])

    def test_text_that_mentions_git(self):
        self.assertEqual(errors("echo 'git commit -m oops'"), [])


class Branch(unittest.TestCase):
    def test_bad_new_branches(self):
        for cmd in ("git checkout -b fix/agent-request-task-view", "git switch -c feat/danilo-reads-documents",
                    "git push -u origin fix/NOS-1289-prazo-dias-uteis", "gh issue develop 12 --name fix/x"):
            self.assertTrue(errors(cmd), cmd)

    def test_good_branches(self):
        for cmd in ("git switch -c feature/NOS-1347-agent-questions", "git branch -m bugfix/NOS-1352-briefing-documents",
                    "git checkout -b release/v0.23.0", "git push -u origin hotfix/GSG-7-login", "git branch -d old/x"):
            self.assertEqual(errors(cmd), [], cmd)

    def test_implement_block(self):
        ok = 'stem="NOS-1-x"; branch="feature/NOS-1-x"\nif true; then\n  git worktree add "$wt" -b "$branch" "$def"\nfi'
        bad = ok.replace("feature/NOS-1-x", "feat/x")
        self.assertEqual(errors(ok), [])
        self.assertTrue(errors(bad))

    def test_unknown_variable_is_skipped(self):
        self.assertEqual(errors('git worktree add "$wt" -b "$branch"'), [])


class PullRequest(unittest.TestCase):
    def test_fill_is_blocked(self):
        self.assertTrue(errors("gh pr create --fill"))

    def test_good_pr(self):
        cmd = "gh pr create --base dev --title \"feat: add question card\" --body-file - <<'EOF'\n" + PR_BODY + "EOF"
        self.assertEqual(errors(cmd), [])

    def test_missing_sections(self):
        errs = errors('gh pr create --title "feat: add question card" --body "## Ticket\nNOS-1"')
        self.assertTrue(any("Escopo" in e for e in errs))

    def test_portuguese_pr_title(self):
        cmd = f'gh pr create --title "feat: cartão de pergunta" --body "{PR_BODY}"'
        self.assertTrue(any("português" in e for e in errors(cmd)))


class Scope(unittest.TestCase):
    def test_out_of_scope(self):
        self.assertEqual(g.check_command("git checkout -b whatever", "/tmp", scope=lambda _p: False), [])

    def test_hook_exit_code(self):
        payload = json.dumps({"tool_input": {"command": "ls"}, "cwd": "/tmp"})
        r = subprocess.run([sys.executable, str(HOOK)], input=payload, text=True, capture_output=True)
        self.assertEqual(r.returncode, 0)


class CheckPr(unittest.TestCase):
    GOOD = "feat(dev): add the pr check\n\nConfere branch, título, corpo e commits do PR no CI.\n"

    def test_good_pr(self):
        msgs = [self.GOOD, "Merge branch 'main' into feature/NOS-1-x\n"]
        self.assertEqual(g.check_pr("feature/NOS-1-pr-check", "feat(dev): add the pr check", PR_BODY, msgs), [])

    def test_bad_pr(self):
        errs = g.check_pr("fix-stuff", "adiciona o check", "sem template", ["wip\n"])
        self.assertTrue(any("branch 'fix-stuff'" in e for e in errs))
        self.assertTrue(any("título 'adiciona o check'" in e for e in errs))
        self.assertTrue(any("seções do template" in e for e in errs))
        self.assertTrue(any(e.startswith("commit 'wip'") for e in errs))

    def test_cli_reads_the_commit_range(self):
        repo = pathlib.Path(subprocess.run(["mktemp", "-d"], capture_output=True, text=True).stdout.strip())
        git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t",
                                         "-c", "commit.gpgsign=false", *a], capture_output=True, text=True)
        git("init", "-q")
        git("commit", "-q", "--allow-empty", "-m", "chore: start")
        base = git("rev-parse", "HEAD").stdout.strip()
        git("commit", "-q", "--allow-empty", "-m", "wip")
        body = repo / "body.md"
        body.write_text(PR_BODY)
        run = subprocess.run([sys.executable, str(HOOK), "check-pr", "feature/NOS-1-x", "feat: add x", str(body),
                              f"{base}..HEAD"], cwd=repo, capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)
        self.assertIn("::error::commit 'wip'", run.stdout)


if __name__ == "__main__":
    unittest.main()
