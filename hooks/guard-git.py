#!/usr/bin/env python3
# guard-git: blocks branches, commits and PRs outside the company pattern (noclaf repos only).
import json
import os
import re
import shlex
import subprocess
import sys

ORGS = [o for o in os.environ.get("NOCLAF_GUARD_ORGS", "Falcao-Tech").split(",") if o]
BRANCH_RE = re.compile(r"^(feature|bugfix|hotfix)/[A-Z][A-Z0-9]*-[0-9]+-[a-z0-9]+(-[a-z0-9]+)*$")
BRANCH_OK = re.compile(r"^(main|master|dev|develop|production|staging|release/v?\d+(\.\d+)*|build/.+-integration|claude/.+|dependabot/.+)$")
TYPES = "feat|fix|refactor|perf|docs|test|chore|build|ci|style|revert|release"
TITLE_RE = re.compile(rf"^({TYPES})(\([a-z0-9._/-]+\))?!?: \S")
TITLE_SKIP = re.compile(r'^(Merge |Revert "|release v\d)')
TRAILER_RE = re.compile(r"^[A-Z][A-Za-z]*(-[A-Za-z]+)+: \S")
PT_WORDS = {"de", "da", "das", "dos", "para", "pra", "com", "sem", "que", "não", "nao", "uma", "na", "nas", "ao",
            "aos", "pelo", "pela", "pelos", "pelas", "quando", "agora", "também", "mais", "ou", "em", "por", "quem",
            "vem", "cada", "seu", "sua", "seus", "suas", "sobre", "entre", "depois", "antes", "ainda", "só", "é"}
PT_WEAK = {"o", "os", "e", "do", "no", "nos", "um"}
EN_WORDS = {"the", "and", "of", "to", "is", "are", "with", "for", "when", "now", "this", "that", "it", "on", "in",
            "at", "by", "from", "into", "only", "not", "every", "its", "their", "without", "after", "before", "or"}
PR_SECTIONS = ["## Ticket", "## Escopo", "## Fora de escopo", "## Arquivos/funções afetados",
               "## Cenários de teste", "## Rollout & kill-switch"]
SEPARATORS = {"&&", "||", ";", "|", "&", "\n", ";;"}
PREFIX = {"then", "else", "elif", "do", "if", "!", "{", "(", "time", "command", "exec", "sudo", "until", "while"}


def words(text):
    return re.findall(r"[a-zà-öø-ÿ]+(?:-[a-zà-öø-ÿ]+)*", text.lower())


def has_accent(text):
    return bool(re.search(r"[áàâãéêíóôõúüç]", text.lower()))


def portuguese(text):
    """Return why the text looks Portuguese, or None. Quoted UI labels do not count."""
    text = re.sub(r"[\"“][^\"”]*[\"”]", " ", text)
    ws = words(text)
    strong = [w for w in ws if w in PT_WORDS]
    if strong:
        return ", ".join(dict.fromkeys(strong))
    if EN_WORDS & set(ws):
        return None
    weak = [w for w in ws if w in PT_WEAK]
    if len(weak) >= 2:
        return ", ".join(dict.fromkeys(weak))
    return "acentos" if has_accent(text) else None


def check_branch(name):
    if not name or "$" in name or BRANCH_OK.match(name) or BRANCH_RE.match(name):
        return []
    return [f"branch '{name}' fora do padrão <feature|bugfix|hotfix>/<CHAVE-123>-<descricao-kebab> "
            "(ex.: feature/NOS-1347-agent-questions). Sem a chave da tarefa, pergunte; nunca invente."]


def check_title(title):
    if TITLE_SKIP.match(title):
        return []
    errs = []
    if not TITLE_RE.match(title):
        errs.append(f"título '{title}' fora do Conventional Commits (<tipo>: <descrição>, tipos {TYPES}).")
    if len(title) > 80:
        errs.append(f"título com {len(title)} caracteres; o máximo é 80.")
    pt = portuguese(title.split(":", 1)[-1])
    if pt:
        errs.append(f"título em português ({pt}); o título é em inglês, no imperativo.")
    return errs


def check_body(lines):
    body = [line for line in lines if line.strip()]
    errs = [f"trailer '{line.split(':')[0]}:' não é permitido; nada depois do corpo."
            for line in body if TRAILER_RE.match(line)]
    if not body:
        return errs + ["falta o corpo: uma linha em português, até 120 caracteres, depois de uma linha em branco."]
    text = [line for line in body if not TRAILER_RE.match(line)]
    if len(text) > 1:
        errs.append(f"corpo com {len(text)} linhas; é uma linha só, em português, até 120 caracteres.")
    if text and len(text[0]) > 120:
        errs.append(f"corpo com {len(text[0])} caracteres; o máximo é 120.")
    joined = " ".join(text)
    if text and not portuguese(joined) and len(EN_WORDS & set(words(joined))) >= 2:
        errs.append("corpo em inglês; o corpo é em português.")
    return errs


def check_message(msg):
    lines = msg.strip("\n").split("\n")
    if not lines or not lines[0].strip() or TITLE_SKIP.match(lines[0]):
        return []
    errs = check_title(lines[0].strip())
    if len(lines) > 1 and lines[1].strip():
        errs.append("falta a linha em branco entre o título e o corpo.")
    return errs + check_body(lines[1:])


def check_pr_body(body):
    missing = [s for s in PR_SECTIONS if s not in body]
    if not missing:
        return []
    return ["corpo do PR sem as seções do template do /deliver §6: " + ", ".join(missing)
            + ". Seção sem conteúdo leva 'n/a', nunca é omitida."]


def split_heredocs(cmd):
    bodies = []

    def keep(m):
        bodies.append(m.group(3))
        return f"__HEREDOC{len(bodies) - 1}__"

    pattern = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n(.*?)\n\s*\2\b", re.S)
    return pattern.sub(keep, cmd), bodies


def segments(cmd):
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|\n")
        lex.whitespace = " \t\r"
        lex.whitespace_split = True
        tokens = list(lex)
    except ValueError:
        return []
    out, cur = [], []
    for tok in tokens:
        if tok in SEPARATORS:
            out.append(cur)
            cur = []
        else:
            cur.append(tok)
    return [s for s in out + [cur] if s]


def strip_prefix(seg):
    i = next((k for k, t in enumerate(seg) if t not in PREFIX and not re.match(r"^\w+=", t)), len(seg))
    return seg[i:]


def git_args(seg):
    """Return (-C dir, args after 'git'), or None when the segment is not git."""
    if not seg or seg[0] != "git":
        return None
    rest, cdir = seg[1:], None
    while len(rest) >= 2 and rest[0] in ("-C", "-c"):
        cdir = rest[1] if rest[0] == "-C" else cdir
        rest = rest[2:]
    return cdir, rest


def opt_values(args, *names):
    vals = []
    for k, a in enumerate(args):
        for n in names:
            if a == n and k + 1 < len(args):
                vals.append(args[k + 1])
            elif n.startswith("--") and a.startswith(n + "="):
                vals.append(a[len(n) + 1:])
            elif not n.startswith("--") and a.startswith(n) and len(a) > len(n):
                vals.append(a[len(n):])
    return vals


def expand(text, env):
    return re.sub(r"\$\{?(\w+)\}?", lambda m: env.get(m.group(1), m.group(0)), text)


def resolve(text, heredocs, env):
    def sub(m):
        return heredocs[int(m.group(1))]
    text = re.sub(r"\$\(cat\s+__HEREDOC(\d+)__\s*\)", sub, text)
    text = expand(re.sub(r"__HEREDOC(\d+)__", sub, text), env)
    return None if re.search(r"\$[({\w]", text) else text


def read_file(path, heredocs, base):
    if path is None:
        return None
    if path in ("-", "/dev/stdin"):
        return heredocs[-1] if heredocs else None
    try:
        with open(os.path.join(base, os.path.expanduser(path))) as f:
            return f.read()
    except OSError:
        return None


def commit_message(args, heredocs, base, env):
    msgs = [resolve(m, heredocs, env) for m in opt_values(args, "-m", "--message")]
    if msgs:
        return None if None in msgs else "\n\n".join(msgs)
    files = opt_values(args, "-F", "--file")
    return read_file(expand(files[0], env), heredocs, base) if files else None


def created_branches(args):
    cmd, rest = args[0], args[1:]
    if cmd == "checkout":
        return opt_values(rest, "-b", "-B")
    if cmd == "switch":
        return opt_values(rest, "-c", "-C", "--create", "--force-create")
    if cmd == "worktree" and rest[:1] == ["add"]:
        return opt_values(rest, "-b", "-B")
    if cmd == "branch":
        if any(a in ("-m", "-M", "--move") for a in rest):
            return [a for a in rest if not a.startswith("-")][-1:]
        flags = {a for a in rest if a.startswith("-")}
        if flags - {"-f", "--force", "--track", "--no-track"}:
            return []
        return [a for a in rest if not a.startswith("-")][:1]
    return []


def pushed_branch(args, base):
    rest = args[1:]
    if not any(a in ("-u", "--set-upstream") for a in rest):
        return None
    refs = [a for a in rest if not a.startswith("-") and not re.match(r"^\d?>", a)]
    ref = refs[1].split(":")[-1].replace("refs/heads/", "") if len(refs) >= 2 else "HEAD"
    return current_branch(base) if ref == "HEAD" else ref


def current_branch(base):
    r = subprocess.run(["git", "-C", base, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def check_git(args, heredocs, base, env):
    if args[0] == "commit":
        msg = commit_message(args, heredocs, base, env)
        return check_message(msg) if msg else []
    if args[0] == "push":
        return check_branch(pushed_branch([expand(a, env) for a in args], base))
    return [e for b in created_branches([expand(a, env) for a in args]) for e in check_branch(b)]


def check_gh(seg, heredocs, base, env):
    if seg[:2] == ["gh", "issue"] and "develop" in seg:
        return [e for b in opt_values(seg, "--name", "-n") for e in check_branch(expand(b, env))]
    if seg[:3] != ["gh", "pr", "create"]:
        return []
    if any(a in ("--fill", "-f", "--fill-first", "--fill-verbose") for a in seg):
        return ["gh pr create com --fill pula o template; passe --title e --body no formato do /deliver §6."]
    titles = [resolve(t, heredocs, env) for t in opt_values(seg, "--title", "-t")]
    errs = [e for t in titles if t for e in check_title(t)]
    bodies = [resolve(b, heredocs, env) for b in opt_values(seg, "--body", "-b")]
    bodies += [read_file(expand(f, env), heredocs, base) for f in opt_values(seg, "--body-file", "-F")]
    if not bodies:
        return errs + ["gh pr create sem --body/--body-file; o corpo segue o template do /deliver §6."]
    return errs + [e for b in bodies if b is not None for e in check_pr_body(b)]


def in_scope(path):
    if os.environ.get("NOCLAF_GUARD", "").lower() == "off" or not os.path.isdir(path):
        return False
    r = subprocess.run(["git", "-C", path, "remote", "get-url", "origin"], capture_output=True, text=True)
    if r.returncode == 0 and any(f"{o.lower()}/" in r.stdout.lower() for o in ORGS):
        return True
    top = subprocess.run(["git", "-C", path, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return top.returncode == 0 and os.path.exists(os.path.join(top.stdout.strip(), "noclaf.json"))


def assign(seg, env):
    """Store `name=value` from an assignment-only segment; return True if it was one."""
    if not seg or not all(re.match(r"^\w+=", t) for t in seg):
        return False
    for t in seg:
        k, v = t.split("=", 1)
        env[k] = expand(v, env)
    return True


def check_command(cmd, cwd, scope=in_scope):
    flat, heredocs = split_heredocs(cmd)
    base, env, errs = cwd, {}, []
    for raw in segments(flat):
        seg = strip_prefix(raw)
        if assign(raw, env) or not seg:
            continue
        if seg[0] == "cd" and len(seg) > 1:
            target = os.path.join(base, os.path.expanduser(expand(seg[1], env)))
            base = target if "$" not in target else base
            continue
        g = git_args(seg)
        where = os.path.join(base, expand(g[0], env)) if g and g[0] else base
        if g and g[1] and scope(where):
            errs += check_git(g[1], heredocs, where, env)
        elif seg[0] == "gh" and scope(base):
            errs += check_gh(seg, heredocs, base, env)
    return errs


def check_pr(branch, title, body, messages):
    """Errors of an opened PR: its branch, title, template body and every non-merge commit."""
    errs = check_branch(branch) + check_title(title) + check_pr_body(body)
    for msg in messages:
        errs += [f"commit '{msg.strip().splitlines()[0]}': {e}" for e in check_message(msg)]
    return errs


def pr_main(argv):
    """CI mode: guard-git.py check-pr <branch> <title> <body-file> <base>..<head>."""
    branch, title, body_file, rng = argv
    with open(body_file, encoding="utf-8") as f:
        body = f.read()
    log = subprocess.run(["git", "log", "--no-merges", "--format=%B%x00", rng],
                         capture_output=True, text=True, check=True).stdout
    errs = check_pr(branch, title, body, [m for m in log.split("\0") if m.strip()])
    for e in errs:
        print(f"::error::{e}")
    return 1 if errs else 0


def main():
    if sys.argv[1:2] == ["check-pr"]:
        return pr_main(sys.argv[2:])
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    cmd = (data.get("tool_input") or {}).get("command") or ""
    if not re.search(r"\bgit\b|\bgh\b", cmd):
        return 0
    errs = check_command(cmd, data.get("cwd") or os.getcwd())
    if not errs:
        return 0
    print("guard-git: bloqueado pelo padrão da empresa (noclaf):\n- " + "\n- ".join(errs)
          + "\nCorrija e rode de novo. Não contorne (--no-verify, NOCLAF_GUARD) sem o OK explícito do usuário.",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
