---
id: 6
description: Commit → push → abre PR de uma branch de trabalho já revisada — normalmente após /implement, mas funciona em qualquer branch de feature (inclusive feita à mão), sem depender dele. Divide docs vs código em Conventional Commits (título em inglês ≤80 chars, corpo em português ≤120 chars), confirma o plano, dispara, **liga o PR ao ticket do NOS** (`nos_attach_pr`, entra em review) e **fecha a issue do GitHub** entregue (validando que não está já completa) — o NOS só vai a `done` depois do veredito do review.
argument-hint: [branch-base]
allowed-tools: Bash, Read, Grep, Glob, Edit, Agent, Skill
model: sonnet
effort: low
---

Faça a entrega (deliver) do trabalho revisado na branch atual: **commit → push → abrir PR**.

Este comando se chamava `/ship`. O Claude Code passou a ter um `/ship` próprio, com outro
formato de commit e de PR — **use sempre `/deliver`**, nunca o `/ship`.

Rode isto quando **já revisou o diff** e está satisfeito. Normalmente vem após o `/implement`
(que faz stage mas deliberadamente nunca commita), mas **funciona em qualquer branch de
trabalho revisada — inclusive uma feita à mão, sem `/implement`**. Se rodou de um worktree do
`/implement`, o passo 7 o remove; branch simples, ele é pulado.

## 0. Detecte o que você vai entregar

A **única** recusa é entregar direto de uma branch-base — nunca commite/abra PR a partir de
`main`/`master`/`dev` ou da default do remote. Rode:

```bash
cur=$(git rev-parse --abbrev-ref HEAD)
def=$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null | sed 's@^origin/@@'); def=${def:-main}
case "$cur" in main|master|dev|"$def") echo "PARE: '$cur' é branch-base — crie uma branch de trabalho antes, OU confirme que isto é um release (§0b)."; exit 1;; esac
echo "branch de trabalho: $cur"
[[ "$cur" =~ ^(feature|bugfix|hotfix)/[A-Z][A-Z0-9]*-[0-9]+-[a-z0-9]+(-[a-z0-9]+)*$ ]] \
  || { echo "PARE: '$cur' fora do padrão <feature|bugfix|hotfix>/<CHAVE-123>-<descricao>"; exit 1; }
```

**Padrão de branch da empresa (obrigatório):** `<tipo>/<referência>-<descrição>` — tipo
`feature` (coisa nova), `bugfix` (bug) ou `hotfix` (bug pesado em produção); referência = chave
da tarefa (`GSG-600`); descrição em kebab-case (`feature/GSG-600-report-profile`). Fora do
padrão → **PARE antes de commitar**: proponha o nome certo (pergunte a chave se não souber) e,
com o OK do usuário, `git branch -m <novo>` — se a antiga já estava no remote, avise que o PR
dela não acompanha o rename.

Passou → **extraia o `ticket-id`** (`[A-Z][A-Z0-9]*-[0-9]+`) pra seção `Ticket` do corpo do PR
(§6) e derive o tipo do commit de código pelo prefixo:

- `feature/…` → **spec**: `feat:` por padrão; leia a spec vinculada em `docs/specs/` pro corpo.
  Sem spec vinculada (branch feita à mão), monte o corpo a partir do diff + dos commits da branch
  e infira o tipo pela natureza do diff (`feat`/`refactor`/…). **Não exija `/implement`.**
- `bugfix/…` → **bug**: `fix:` por padrão.
- `hotfix/…` → **bug em produção**: `fix:` por padrão; sugira a branch de produção como base (§1).

### 0b. Exceção: release (`master → production`)

Levar o que já está no `master` para a branch de produção **é** shipar de uma branch-base, e é a
única vez que isso vale. Reconheça pelo **pedido explícito** do usuário ("release", "subir pra
produção", base `production`) — nunca por conta própria. Nesse modo:

- **Não há stage nem commit.** O conteúdo já foi commitado e revisado nos PRs que entraram no
  `master`. Pule §3, §4 e §5.
- **§2 vira outra coisa:** em vez de rodar lint/build localmente, confira que o CI está verde **no
  commit exato** que o PR leva (`gh run view <id> --json headSha,conclusion`) — é esse commit que
  vai para a EC2, e um "verde" de outro SHA não diz nada sobre ele. Rodar as suítes local por cima
  é bom, mas o que decide é o SHA bater.
- O PR é `gh pr create --base production --head master`, título `release: <o que vai>`, corpo no
  template de §6 — e nele **o que NÃO foi** importa tanto quanto o que foi.
- **§6c (tag) é obrigatório num release** e opcional no resto.
- §7 (fechar issues) vale como sempre; §8 não tem worktree a remover.

## 1. Escolha a base do PR — pergunte PRIMEIRO, antes de qualquer commit

Se `$ARGUMENTS` deu uma branch base, use-a. Senão, peça ao usuário para escolher a **base de destino do PR**: `dev`, `master` (ou `main`), ou um nome de branch custom que ele digite. Guarde como `<base>`. Faça isso logo de cara para que nada seja commitado antes do destino ser conhecido.

## 2. Gate de segurança — lint + build precisam estar verdes

O usuário pode ter mexido no código durante o review. Re-rode **lint + build/type-check + testes** — **este é o mesmo bloco do `/implement §4`** (mantenha idêntico). Se vermelho → **PARE** e reporte; nunca dê push em código quebrado.

```bash
set -uo pipefail
# Carimbo: o mesmo estado (HEAD + diff + não rastreados) já verde não roda a suíte de novo.
stamp="$(git rev-parse --git-dir)/noclaf-verify"
key=$( { git rev-parse HEAD; git diff HEAD; git ls-files -o --exclude-standard -z | xargs -0 shasum 2>/dev/null; } | shasum | cut -c1-40)
[ "$(cat "$stamp" 2>/dev/null)" = "$key" ] && { echo "✅ verde (carimbo $key: nada mudou desde o último gate)"; exit 0; }
fail=0; step(){ echo "▶ $*"; "$@" || fail=1; }
if [ -f package.json ]; then
  pm=npm; [ -f yarn.lock ] && pm=yarn; [ -f pnpm-lock.yaml ] && pm=pnpm
  echo "scripts:"; node -e "for(const s of Object.keys(require('./package.json').scripts||{}))console.log(' - '+s)"
  for k in $(node -e "const x=require('./package.json').scripts||{};for(const k of Object.keys(x))if(/^(lint|type-?check|build|test)$/.test(k))console.log(k)"); do step $pm run "$k"; done
elif [ -f pyproject.toml ] || [ -f setup.cfg ]; then
  command -v ruff >/dev/null && step ruff check .; command -v mypy >/dev/null && step mypy .; step pytest -q
elif [ -f Cargo.toml ]; then
  step cargo clippy -q; step cargo build -q; step cargo test -q
fi
[ "$fail" = 0 ] && echo "$key" > "$stamp" && echo "✅ verde" || { echo "❌ vermelho"; exit 1; }
```

## 2b. Passada de qualidade — passo OBRIGATÓRIO, achados consultivos

**Sempre** invoque a skill **`review-changes`** sobre o diff a ser commitado (staged + as mudanças tracked sujas) — **nunca pule; nunca faça stage ou commit antes dela rodar.** Ela é **somente-leitura e só-qualidade** — bloat de comentários primeiro, depois duplicação / abstração / formatação / qualidade; ela NÃO caça bugs de correção (isso é o `/code-review`). Aplique as limpezas triviais + de comentários que o usuário aprovar; levante qualquer coisa mais substancial para uma decisão. Se as correções aplicadas mexeram no código, **re-rode o passo 2** (lint + build). Rodá-la é **obrigatório**; os **achados** são consultivos — eles informam o commit e nunca bloqueiam o ship.

## 3. Stage (respeitando a intenção)

- Se o usuário já deu stage num subconjunto, **respeite** — não re-stage por cima da escolha dele.
- Se nada estiver staged, dê stage nas mudanças deste trabalho: modificações tracked + os arquivos que este trabalho adicionou. **Respeite o `.gitignore`; nunca dê stage em `node_modules`, `.env*`, saída de build, ou na cópia da nota do bug.** Na dúvida, prefira caminhos explícitos a `git add -A`.

## 4. Divida em Conventional Commits (docs vs código)

Agrupe as mudanças staged em até dois commits:

- **`docs:`** — tudo em `docs/` (o arquivo da spec, agora `status: done`, mais quaisquer atualizações de docs). Para bugs isso normalmente fica vazio (a nota é transitória/não versionada) — **pule o commit de docs se não houver nada tracked**.
- **`<feat|fix|refactor|…>:`** — a implementação. Escolha o tipo pela natureza da mudança (`feat:` comportamento novo, `fix:` um bug, `refactor:` sem mudança de comportamento), conforme Conventional Commits.

Formato da mensagem de **cada** commit:

- **Título:** `<type>: <short English description>` — modo imperativo, **≤ 80 chars no total** (o prefixo `type:` conta para isso).
- Linha em branco.
- **Corpo:** a descrição de verdade **em português, ≤ 120 chars**, em uma linha. Nada depois dela — sem trailers.

O hook `guard-git` barra no `git commit` o que fugir disso (e no `gh pr create`, PR sem as seções
do §6). Bloqueou → corrija a mensagem e rode de novo; **nunca** contorne com `--no-verify`.

## 5. Confirme antes de qualquer coisa sair da máquina

Mostre ao usuário e **espere aprovação explícita**:

- o plano de commits — o título de cada commit + o corpo em português + seus arquivos (`git diff --cached --stat` por grupo),
- o alvo do push (branch) e a **base do PR** `<base>`.
  Só prossiga com um OK explícito. Push + PR são visíveis para o time e chatos de desfazer — este gate é justamente o ponto.

## 6. Commit, push, abra o PR

- Crie o(s) commit(s) em ordem: **`docs:` primeiro, depois o commit de código.**
- **Push** com upstream: `git push -u origin <branch>`. Sem remote `origin`? → **PARE** com orientação; não fabrique um remote.
- **Abra o PR** para `<base>` com `gh pr create --base <base> --head <branch>`:
  - **Título** = o título do commit de código (caia de volta para o título de docs se não houver commit de código).
  - **Assignee** = `--assignee @me` — quem abre o PR é o responsável.
  - **Label** = `--label <um>`, escolhido pelo tipo do commit de código: `fix:` → `bug`; PR só de `docs:` → `documentation`; qualquer outro (`feat`/`refactor`/…) → `enhancement`. **Só os labels padrão do GitHub** — nunca `ready-for-agent` nem labels custom, a menos que o usuário peça. Se o `gh` recusar porque o label não existe no repo, re-rode sem `--label` e avise.
  - **Corpo** = o **template estruturado** abaixo (seções fixas, nesta ordem). Preencha cada
    uma a partir da fonte (spec/bug/ticket); sem conteúdo pra uma seção, escreva `n/a` —
    **nunca omita o cabeçalho**: o formato fixo é o que o review automatizado (ex.: Visor)
    consome. A seção `Ticket` é a âncora legível por máquina — liste o `ticket-id` extraído da
    branch (§0) e/ou os identificadores do registro de tickets (§7); vários ids num build
    multi-ticket → liste todos.

    **Uma keyword por issue, uma issue por linha.** `Closes #82 #83 #84` fecha **só a #82**: o
    GitHub associa a keyword apenas à referência imediatamente seguinte, e ignora o resto da
    lista. Repita a palavra em cada linha — `Closes #82` / `Closes #83`. Issue de outro repo
    → `Closes Falcao-Tech/outro-repo#7`. Task do NOS (`NOS-151`) **não** é issue do GitHub:
    liste sem keyword, ela sai de `code_review` pelo veredito do review, não pelo merge.

    ```markdown
    ## Ticket
    - Closes #82
    - Closes #83
    - NOS-151 (task do NOS — fecha pelo review, não pelo merge)
    <uma linha por item; `sem ticket vinculado` se não houver nenhum>

    ## Escopo
    <o que este PR entrega — 1-3 linhas>

    ## Fora de escopo
    <o que deliberadamente ficou de fora (do `Fora de escopo` da spec, quando houver)>

    ## Arquivos/funções afetados
    <lista curta dos arquivos/funções tocados>

    ## Cenários de teste
    <checklist `- [ ]`: SPEC → os Critérios de aceitação; BUG → a reprodução que deixou de reproduzir>

    ## Rollout & kill-switch
    <como reverter / flag de feature; `n/a` se a mudança não tem risco de rollout>
    ```
  - `gh` faltando / não autenticado, ou sem remote do GitHub? → o commit + push ainda dão certo; **pule o PR**, imprima o comando `gh pr create …` exato para o usuário rodar e diga o porquê.
- **PR aberto com sucesso e há um `task_id` do NOS vinculado** (§0/registro de tickets) →
  chame `nos_attach_pr(task_id, pr_url)` **na hora**. Ela grava a URL do PR na task, seta
  `review_state=pending` e move o status pra `code_review` — é o que liga o ticket ao ciclo de
  review (interno + `pr-reviewer` independente, fora deste comando). Sem `task_id` vinculado →
  pule, nada a anexar.

## 6b. Verifique que o conteúdo REALMENTE saiu — gate duro, antes de qualquer coisa destrutiva

Abrir PR **não** prova que o trabalho foi publicado: um `git add` por caminhos explícitos pode
ter deixado arquivo novo de fora, o push pode ter subido um HEAD velho, e o PR pode nascer com
diff vazio. Some isso ao `worktree remove --force` do §8 e o trabalho **desaparece** com o PR
aberto. Rode **este bloco** e só siga se ele imprimir `✅`:

```bash
set -uo pipefail
base="__BASE__"; branch="__BRANCH__"; fail=0
# 1. Nada relevante ficou fora do commit (arquivos ignorados não aparecem aqui).
dirty=$(git status --porcelain)
[ -n "$dirty" ] && { echo "❌ mudança não commitada:"; echo "$dirty"; fail=1; }
# 2. O remote tem exatamente o que o local tem.
git fetch -q origin "$branch" 2>/dev/null || true
remote=$(git rev-parse "origin/$branch" 2>/dev/null || echo "")
[ "$(git rev-parse HEAD)" = "$remote" ] || { echo "❌ origin/$branch não bate com HEAD (push não subiu tudo)"; fail=1; }
# 3. A branch carrega commits em relação à base do PR.
[ "$(git rev-list --count "origin/$base..HEAD" 2>/dev/null || echo 0)" -gt 0 ] || { echo "❌ nenhum commit em relação a $base"; fail=1; }
# 4. O PR tem diff de verdade (pulado se não houver gh).
files=$(gh pr view "$branch" --json files -q '.files|length' 2>/dev/null || echo skip)
[ "$files" = "0" ] && { echo "❌ PR aberto com 0 arquivos"; fail=1; }
# 5. Toda issue citada na seção `Ticket` é de fato fechada pelo PR. Conta REFERÊNCIAS, não
#    keywords: `Closes #82 #83` tem 1 keyword e 2 refs, e o GitHub fecha só a #82.
refs=$(gh pr view "$branch" --json body -q '.body' 2>/dev/null | awk '/^## Ticket/{f=1;next} /^## /{f=0} f' | grep -oE '#[0-9]+' | wc -l | tr -d ' ')
linked=$(gh pr view "$branch" --json closingIssuesReferences -q '.closingIssuesReferences|length' 2>/dev/null || echo "$refs")
[ "$refs" -ne "$linked" ] && { echo "❌ a seção Ticket cita $refs issues mas o PR fecha $linked — repita a keyword em cada uma"; fail=1; }
[ "$fail" = 0 ] && echo "✅ conteúdo publicado ($files arquivos no PR)" || { echo "PARE: worktree e branch PRESERVADOS"; exit 1; }
```

Vermelho → **PARE**: não remova o worktree, não feche issue, não marque nada como entregue.
Reporte o que falhou (o `git status` do bloco já diz quais arquivos ficaram de fora) e conserte
— normalmente é dar stage no que faltou, commitar e repetir o §6.

## 6c. Tag de versão — obrigatória no release, antes do merge

Tag é o único registro de **o que foi ao ar quando**: sem ela, descobrir que versão está numa
EC2 vira arqueologia de merge commit. **Só rode depois do §6b verde** — tag em commit que não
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

## 7. Feche as issues do GitHub entregues (o NOS fica em review, não vai a `done` aqui)

Só se o **push + PR do passo 6 deram certo** — o trabalho foi entregue **ao review**, não ao
cliente ainda. Descubra os identificadores no registro: `docs/tickets/<stem>.md` (o `task_id` do
NOS / `#N` do GitHub que o `/to-tickets` gravou) e/ou o `issue:` do frontmatter da spec.

- **GitHub** (se `gh` disponível) → **todas** as issues entregues, não só a primeira; e
  **cheque o estado antes** de cada uma (idempotente — nunca re-feche o que já está completo).
  Rode o laço com a lista completa de números:

  ```bash
  pr_url="__PR_URL__"
  for n in __ISSUES__; do                       # ex.: 82 83 84 85
    st=$(gh issue view "$n" --json state -q .state 2>/dev/null || echo MISSING)
    case "$st" in
      OPEN)    gh issue close "$n" --comment "Entregue no PR $pr_url" >/dev/null && echo "fechada #$n";;
      CLOSED)  echo "já fechada #$n — pulada";;
      *)       echo "não encontrada #$n — ignorada";;
    esac
  done
  ```
- **NOS** → **nada a fazer aqui.** `nos_attach_pr` (§6) já moveu a task pra `code_review`; o
  `/deliver` **não** move mais incondicionalmente pra `done`/`delivered` nem chama
  `nos_record_delivery` neste passo — isso passou a depender do **veredito do review**
  (`nos_set_review(approved, advance)`, tratado pelo loop de review, fora deste comando). Uma
  task sem PR vinculado (branch feita à mão, sem `task_id`) segue como estava.

Branch feita à mão, sem issue/task vinculada → pule este passo. **Nunca invente** uma issue
pra fechar.

## 8. Remova o worktree (só se o push deu certo)

**Só se o gate do §6b imprimiu `✅`.** Push falhou, foi pulado (sem remote), ou o gate acusou
qualquer coisa → **mantenha** o worktree; nunca remova trabalho que não está comprovadamente no
remote. O `--force` abaixo apaga mudança não commitada sem perguntar — é o §6b que torna isso
seguro, ele é pré-requisito, não recomendação. Rode **este bloco de uma vez** (determinístico —
não precisa `git worktree list` pra "descobrir" o path):

```bash
set -euo pipefail
here=$(git rev-parse --show-toplevel)                       # o worktree atual
main=$(git worktree list --porcelain | sed -n '1s/^worktree //p')
if [ "$here" != "$main" ]; then
  cd "$main"                                                 # não dá pra remover o worktree em que se está
  # `if` (não `&&`): sob `set -e`, um grep sem match derrubaria o bloco inteiro.
  if git -C "$here" status --porcelain | grep -q .; then echo "PARE: worktree sujo — nada é removido"; exit 1; fi
  git worktree remove --force "$here"                        # --force: deps/.env/cache não versionados vivem lá
  echo "worktree removido: $here (branch mantida)"
else
  echo "sem worktree (branch simples) — nada a remover"
fi
```

A **branch é mantida** (o PR aponta pra ela); só o diretório sai. Re-checkout depois se
precisar de follow-up.

## 9. Handoff

Imprima, nesta ordem: os SHAs dos commits + títulos, a branch com push feito, a **issue do GitHub fechada** (`#N`, ou "nenhuma vinculada") e a **task do NOS ligada ao PR e em review** (`task_id`/`key`, `review_state=pending`, ou "nenhuma vinculada" — lembrando que ela só chega a `done` após o veredito do review), e se o **worktree foi removido** (`<path>`, de volta no repo principal com a branch preservada) ou **mantido** (com o porquê). **Por último, em sua própria linha: a URL do PR** — a saída clicável do `gh pr create` — ou o motivo do skip se o passo do PR foi pulado. O link do PR é a última coisa que o usuário vê.
