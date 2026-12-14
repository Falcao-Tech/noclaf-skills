---
id: 6
description: Commit → push → abre PR de uma branch de trabalho já revisada — normalmente após /implement, mas funciona em qualquer branch de feature (inclusive feita à mão), sem depender dele. Confirma o plano e roda o `noclaf deliver` (commits no padrão, push, PR com template, conferência da publicação, remoção do worktree), **liga o PR ao ticket do NOS** (o próprio comando; `nos_attach_pr` só se ele não ligou) e **fecha a issue do GitHub** entregue (validando que não está já completa) — o NOS só vai a `done` depois do veredito do review.
argument-hint: [branch-base]
allowed-tools: Bash, Read, Write, Grep, Glob, Edit, Agent, Skill
model: sonnet
effort: low
---

Faça a entrega (deliver) do trabalho revisado na branch atual: **commit → push → PR**.

Este comando se chamava `/ship`. O Claude Code tem um `/ship` próprio, com outro formato de
commit e de PR — **use sempre `/deliver`**, nunca o `/ship`.

O mecânico é **um comando**, `noclaf deliver`: ele confere a branch, exige o carimbo verde do
`noclaf verify`, valida as mensagens e o corpo do PR **antes** de commitar, separa `docs/` em
commit próprio, dá push, abre (ou atualiza) o PR com assignee e label, confere que tudo foi
publicado e só então remove o worktree. Seu trabalho aqui é o que pede julgamento: a base, as
mensagens, o corpo do PR e o OK do usuário. **Não** reproduza esses passos com `git`/`gh` à mão.

## 0. Base e release

- **Base do PR:** `$ARGUMENTS` se veio; senão a padrão do remoto. Pergunte só se a branch indicar
  outra coisa (ex.: `hotfix/…` → branch de produção).
- Branch fora do padrão `<feature|bugfix|hotfix>/<CHAVE-123>-<descricao>` → o comando recusa.
  Proponha o nome certo e, com o OK do usuário, `git branch -m <novo>` (se a antiga já estava no
  remoto, avise que o PR dela não acompanha).
- **Release (`master → production`)** — só com pedido explícito ("release", "subir pra produção").
  Não há commit: confira que o CI está verde **no SHA exato** que vai (`gh run view <id> --json
  headSha,conclusion`), abra `gh pr create --base production --head master` com título
  `release: <o que vai>` e o template abaixo (o que **não** foi importa tanto quanto o que foi),
  e faça o §5 (tag). Pule o resto.

## 1. Gate e qualidade

1. `noclaf verify` — verde, ou **PARE** e reporte. Se já está verde, ele responde na hora pelo carimbo.
2. **Sempre** invoque a skill **`review-changes`** sobre o diff (nunca pule; nunca commite antes
   dela). Achados são consultivos: aplique o que o usuário aprovar. Mexeu no código → `noclaf verify` de novo.

## 2. Monte as mensagens e o corpo do PR

- **Commit de código:** título `<feat|fix|refactor|…>(escopo)?: <inglês, imperativo>` (≤ 80) +
  corpo **uma linha em português** (≤ 120), sem trailers. O tipo segue a branch (`feature/` →
  `feat` por padrão, `bugfix/`/`hotfix/` → `fix`) e a natureza do diff.
- **Mudou algo em `docs/` e em código?** Passe também `--docs-title "docs: …"` e `--docs-body`.
- **Stage:** o comando dá stage em tudo, mesmo que parte já esteja no stage (respeitando `.gitignore`,
  recusando `.env*` e `node_modules`): o `verify` carimba a árvore inteira e o worktree é apagado depois.
- **Corpo do PR** num arquivo, com as seções nesta ordem — sem conteúdo → `n/a`, **nunca** omita
  o cabeçalho (o review automatizado lê esse formato):

  ```markdown
  ## Ticket
  - Closes #82
  - Closes #83
  - NOS-151 (task do NOS — sai de review pelo veredito, não pelo merge)

  ## Escopo
  <o que este PR entrega — 1-3 linhas>

  ## Fora de escopo
  <o que ficou de fora de propósito>

  ## Arquivos/funções afetados
  <lista curta>

  ## Cenários de teste
  <checklist `- [ ]`: SPEC → critérios de aceitação; BUG → a reprodução que deixou de reproduzir>

  ## Rollout & kill-switch
  <como reverter / flag; `n/a` se não há risco>
  ```

  **Uma keyword por issue:** `Closes #82 #83` fecha só a #82 — o comando recusa. Issue de outro
  repo → `Closes Falcao-Tech/outro#7`.

## 3. Confirme e entregue

Mostre ao usuário o plano — títulos e corpos dos commits, arquivos (`git status --short`), branch
e base — e **espere OK explícito** (no `/build --auto`, o modo autônomo já é o OK). Antes, se
quiser, confira tudo sem efeito com `--dry-run`. Então:

```bash
noclaf deliver --title "<título>" --body "<linha em pt>" --pr-body <arquivo> \
  [--docs-title "docs: …" --docs-body "<linha>"] [--base <base>] [--draft]
```

Saída `ok: false` → os `problems` dizem o que corrigir; corrija e rode de novo. Mudança de tela
num repo com `qa` no `noclaf.json` só entrega depois de um `noclaf qa` verde com os mesmos
arquivos. **Nunca** use `--skip-verify`, `--skip-qa` nem `--no-verify` sem o OK explícito do usuário. `pr.error` (sem `gh`, sem
permissão) → commits e push já foram; passe ao usuário o erro e o `gh pr create` a rodar.
`published: false` → o worktree **fica**; não feche issue nem marque nada como entregue.

## 4. Ligue o PR ao ticket

Só com `published: true`:

- **NOS:** o `noclaf deliver` já liga o PR à tarefa da chave da branch (grava o PR,
  `review_state=pending`, status `code_review`) e diz como foi em `nos`:
  - `nos.ok: true` → ligado; **não** chame `nos_attach_pr` de novo.
  - `nos.ok: false` (sem chave na branch, sem `noclaf.json`, sem acesso) ou saída sem `nos` (CLI
    antigo) → com `task_id` vinculado (registro de tickets / chave), chame `nos_attach_pr(task_id,
    pr.url)` na hora; sem tarefa, passe o `nos.warning` adiante no handoff.

  A tarefa só vai a `done` pelo veredito do review (`nos_set_review`), fora deste comando.
- **GitHub:** feche **todas** as issues entregues que ainda estiverem abertas (cheque o estado antes;
  nunca re-feche, nunca invente issue):

  ```bash
  for n in __ISSUES__; do
    st=$(gh issue view "$n" --json state -q .state 2>/dev/null || echo MISSING)
    [ "$st" = OPEN ] && gh issue close "$n" --comment "Entregue no PR __PR_URL__" >/dev/null && echo "fechada #$n"
  done
  ```

## 5. Tag de versão — obrigatória no release, antes do merge

Tag é o único registro de **o que foi ao ar quando**: sem ela, descobrir que versão está numa
EC2 vira arqueologia de merge commit. **Só rode depois do `noclaf deliver` com `published: true`** — tag em commit que não
subiu é pior que tag nenhuma. Fora de release, pule (ou tague se o usuário pedir).

Descubra a última tag e proponha a próxima — **não invente esquema, continue o que o repo já usa**:

```bash
set -uo pipefail
head="__HEAD__"                                   # o commit que o PR leva (normalmente origin/master)
ultima=$(git tag -l 'v[0-9]*' --sort=-v:refname | head -1)
if [ -z "$ultima" ]; then echo "repo sem tag — combine o esquema com o usuário antes de criar a primeira"; exit 0; fi
if [ "$(git rev-list --count "$ultima..$head")" = 0 ]; then echo "$head já está coberto por $ultima — nada a tagar"; exit 0; fi
IFS=. read -r maj min pat <<EOF
${ultima#v}
EOF
# Só `fix`/`chore`/`docs`/`test`/`refactor` desde a última tag → patch; qualquer `feat` → minor.
if git log --no-merges --format='%s' "$ultima..$head" | grep -qvE '^(fix|chore|docs|test|refactor)(\(.*\))?:'; then
  nova="v$maj.$((min+1)).0"
else
  nova="v$maj.$min.$((pat+1))"
fi
echo "última: $ultima ($(git log -1 --format=%cs "$ultima"))"
echo "desde ela: $(git rev-list --count --no-merges "$ultima..$head") commits"
echo "proposta: $nova em $(git rev-parse --short "$head")"
```

**Confirme `$nova` com o usuário** (o bump é palpite de uma regex; só ele sabe se a entrega é
minor ou major). Então crie **anotada** — tag leve não guarda mensagem, autor nem data:

```bash
git tag -a "$nova" "$head" -F - <<'MSG'
<uma linha: o que este release entrega>

<corpo: o que muda para quem usa, o que NÃO foi junto, e o que exige passo manual
(migration, chave de config, ordem de deploy). Copie o idioma e o estilo das tags
que já existem no repo — `git tag -l --format='%(contents)' <tag-anterior>`.>
MSG
git push origin "$nova"
git ls-remote --tags origin "refs/tags/$nova" | grep -q . && echo "✅ $nova no remote" || echo "❌ tag não chegou ao remote"
```

Três coisas que dão errado aqui:

- **Lacuna de tags.** Se entregas foram a produção sem tag entre a última e esta, **não renumere
  o passado** — criar `v0.4.0`…`v0.8.0` em commits antigos reescreve uma história que ninguém
  viveu, e alguns daqueles merges eram hotfix, não entrega. Tague o ponto atual e **diga a lacuna
  na mensagem** ("primeira tag desde a vX.Y.Z; as N entregas entre as duas foram sem tag").
- **Onde a tag mora.** Aqui ela cai no commit que o PR leva, não no merge commit que a produção
  vai ganhar. Não faz diferença para `git describe` (o commit vira ancestral do merge). Se o repo
  tagueia historicamente o merge commit, ou você segue essa convenção **depois** do merge, ou
  aceita a daqui — e registra a escolha. Nunca mova tag já publicada sem avisar: exige `--force`
  no push e quebra o clone de quem já a puxou.
- **Tag antes do merge é uma promessa.** Se o PR for rejeitado ou mudar depois dela, a tag aponta
  para algo que nunca foi ao ar: delete (`git tag -d` + `git push origin --delete`) em vez de
  deixar mentir.

## 6. Handoff

Nesta ordem: SHAs + títulos dos commits, branch publicada, issues do GitHub fechadas (ou
"nenhuma"), task do NOS ligada e em review (ou "nenhuma"), worktree removido ou mantido (com o
porquê). **Por último, sozinha na linha: a URL do PR.**
