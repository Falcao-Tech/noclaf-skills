---
id: 1
description: Motor único de execução — implementa uma spec READY (docs/specs/), corrige um bug (docs/bugs/) ou entrega um conjunto de tickets, com o mesmo pipeline: detecção do tipo, gate de status + clarificação, `noclaf start` (worktree no padrão), build conforme as convenções do repo, `noclaf verify` verde, promoção de ADR, e STAGE (nunca commit).
argument-hint: <id/caminho/título de spec ou bug | descrição dos tickets>
allowed-tools: Bash, Read, Write, Edit, Grep, Glob, Agent
model: sonnet
effort: high
---

Implemente o trabalho: **$ARGUMENTS**

Você é um engenheiro sênior transformando intenção em código funcionando. Este é o
**único comando de execução** do loop — ele detecta o tipo de trabalho e roda o mesmo
motor, com os passos específicos de cada tipo.

## 0. Detecte o tipo de trabalho (roteamento)

Case `$ARGUMENTS` e escolha **um** modo:

- Varra `docs/specs/**/*.md` (frontmatter `id`/`title`/`status`) → match ⇒ **SPEC**.
- Varra `docs/bugs/**/*.md` (nome do arquivo / `title`) → match ⇒ **BUG**.
- `docs/tickets/*.md`, um número/URL de issue do GitHub, tasks do NOS, ou descrição livre de
  tickets ⇒ **TICKETS** (a fonte de tickets é o contrato; ver passo 3).

Vários matches (ou spec **e** bug batem) → mostre os candidatos e pergunte. Nenhum match
e não parece tickets → diga claramente; não invente caminho. `$ARGUMENTS` vazio → liste
specs (`id`, `title`, `status`) **e** bugs (`title`, `status`) e pergunte qual.

## 1. Gate de status + clarificação (bloqueio total — nenhum código até estar limpo)

Leia o item **por inteiro** primeiro.

- **SPEC** — cheque `status:`: `draft` → PARE ("refine e vire `ready` primeiro");
  `ready` → siga; `in-progress` → retome do 1º item não marcado em **Tarefas**; `done`
  → confirme antes de reaplicar. Leia Resultado, Escopo (incl. **Fora de escopo**),
  Restrições, Questões em aberto, Design, Tarefas, Critérios de aceitação, Registro de decisões.
- **BUG** — `fixed` → confirme; `open` → siga. Leia Reprodução, Esperado, Atual, Correção.
- **TICKETS** — confirme que o conjunto está completo e sem ambiguidade.

**Gate de clarificação (vale pros três).** Só está pronto quando *nada* ficou em aberto.
Procure **cada** ponto não resolvido — item de Questões em aberto sem resposta; qualquer
`TBD`/`TODO`/`???`/`<...>`, linha vazia em Design/Tarefa/Aceitação, "decidir depois" — e
qualquer campo que você precise (Esperado do bug, comportamento pretendido) ambíguo de um
jeito que só o usuário resolve. Se existir nem que seja um: PARE, devolva como perguntas
**numeradas**, obtenha resposta pra **cada**, registre (Registro de decisões da spec /
nota do bug / reafirmação pros tickets) e limpe. `status: ready` **não** dispensa isto.
O que *você* consegue resolver diagnosticando (passo 3, bug) — diagnostique, não trave;
mas nunca adivinhe o que o usuário quis dizer.

## 2. Abra o trabalho — `noclaf start`

Branch, worktree, dependências, `.env*`, mapa do repo, IDE e link da issue são **um comando**.
Não explore com `ls`/`git branch`/`git worktree list` e não monte nada à mão:

```bash
noclaf start <CHAVE> <descrição em 2-5 palavras> [--type bugfix|hotfix] [--issue <N>] [--base <branch>]
```

- **Chave** (`[A-Z][A-Z0-9]*-[0-9]+`, ex.: `NOS-151`): do ticket, do `issue:` da spec ou da nota do
  bug. `#N` do GitHub **não** serve. Sem chave → **PARE e pergunte**; nunca invente.
- **Tipo:** SPEC/TICKETS → `feature` (padrão). BUG → `--type bugfix`; `hotfix` só com `kind: hotfix`
  na nota. Na dúvida, pergunte.
- **`--issue N`** quando houver issue do GitHub: preenche o *Development* dela.

`unknown command 'start'` → a CLI está velha: `npm install -g @noclaf/cli` e repita (nunca
monte o worktree à mão). Ele devolve JSON com `worktree`, `branch`, `install` e `ide`; branch que já existe é reaproveitada
(`reused: true`). **Faça todo o resto dentro de `worktree`.** Instalação com `falhou:` → resolva
antes de codar. Depois:

- **SPEC/BUG:** copie `docs/specs|bugs/<file>.md` pro worktree e **delete a original** da working
  tree de origem se ainda não estava commitada; se estava, avise no handoff.
- **SPEC:** vire `ready → in-progress` e crie um pequeno **arquivo de progresso** espelhando as Tarefas.

## 3. Implemente

- **SPEC** — as **Tarefas em ordem**; após cada uma marque a caixa na spec + atualize o
  progresso. Delegue blocos grandes e independentes a subagentes se ajudar, mas seja dono
  da integração.
- **BUG** — **reproduza + diagnostique o root cause** (não o sintoma). Bug não trivial
  (causa incerta, raio amplo, vários módulos) → lance um agente **Explore** somente-leitura
  pra fixar root cause + call sites antes de mexer; bug trivial/localizado → pule o agente;
  log de erro colado → a skill `debug-log` é o caminho mais rápido. Faça a **mudança
  mínima** que resolve a raiz (não workaround) e adicione/ajuste um **teste de regressão**
  se o projeto tiver testes.
- **TICKETS** — resolva a fonte (`docs/tickets/<...>.md`, sub-issues de uma issue do GitHub
  via `gh`, ou tasks do NOS) e trabalhe o **frontier**: só tickets cujos bloqueadores estão
  **todos done**, **um por vez**, respeitando o DAG. Ao terminar um, marque-o (checkbox no
  arquivo / `gh issue close` / `nos_move_task`) e **limpe o contexto antes do próximo**.
  Nunca pegue um ticket com bloqueador pendente.
- **Todos:** respeite as convenções do repo (`CLAUDE.md`/`AGENTS.md` — idioma dos
  identificadores, migrations, onde vai schema/util, estilo de comentário). Construa
  exatamente o pedido, **sem gold-plating**. **Comente com parcimônia** — só o *porquê* não
  óbvio, nunca o *o quê*. Onde houver seams pré-combinados, use **TDD** (teste que falha
  primeiro). Durante o trabalho, `noclaf verify --changed` — não deixe tudo pro fim.

## 4. Verifique — `noclaf verify`

O gate é **um comando**. Ele descobre lint/typecheck/build/testes do repo, usa a versão de Node
dele (inclusive a do CI, via mise), roda num ambiente Python compartilhado e grava um **carimbo**:
o mesmo código já verde não roda de novo.

```bash
noclaf verify --changed   # durante o trabalho: lint e testes só do que mudou (build inteiro)
noclaf verify             # antes do handoff: o gate inteiro — é ele que o /deliver exige
```

- Vermelho → leia o `tail` do passo que falhou (o log inteiro está em `log`) e conserte. **Não**
  rode a suíte de novo "por garantia" nem passo a passo à mão: o `verify` já fez.
- Repo que precisa de ambiente próprio (chave de teste, banco SQLite…) declara no `noclaf.json`:
  `"verify": { "env": { … }, "steps": [{ "name", "run", "changed" }] }`. Repo cuja suíte inteira
  é lenta demais para rodar por PR (fica no CI) declara `"deliver": "changed"`: aí o `/deliver`
  aceita o verde do `--changed`. Sem config, não invente comando — avise o usuário.

- **SPEC** — **rastreabilidade:** cada **Critério de aceitação** mapeia pra uma **Tarefa**
  marcada (refs `(T…)`); sinalize Tarefa sem critério e critério sem Tarefa. Marque só os
  critérios que você **de fato** verificou; o que depende de infra que você não roda (ex.:
  DB ao vivo) fica anotado como deploy-time.
- **BUG** — confirme que a **reprodução não reproduz mais**.

### QA de tela — `noclaf qa`

Cenário `[auto]` que só se prova **na tela** (texto, estado, perfil) vira um arquivo de cenários
fora do diff, nunca navegador na mão nem print lido um a um:

```js
// <scratchpad>/<KEY>.qa.mjs — fora do repo, para não entrar no commit
export const role = 'gerente';                 // perfil de login (qa.roles do noclaf.json)
export const views = ['light', 'dark', 'm375'];
export default {
  'QA2 gerente vê o total do mês': async ({ page, goto, see }) => {
    await goto('/reports/hours');
    await see('Total do mês');
    await page.getByRole('button', { name: 'Exportar' }).waitFor();
  },
};
```

```bash
noclaf qa <scratchpad>/<KEY>.qa.mjs             # uma linha ok/fail por cenário e vista, print em disco
noclaf qa <scratchpad>/<KEY>.qa.mjs --only QA2  # só o que você mexeu
```

- O comando cuida de login por perfil (sessão salva e renovada), vistas, script de início, subir
  o app (`qa.serve`) e prints. O seu arquivo só **navega e afirma**: `getByRole`/`see` com os
  textos exatos do Roteiro.
- Falhou → leia `error` do resultado; abra o `screenshot` **só** dela. Verde não precisa de print lido.
- Config no `noclaf.json` → `"qa": { "baseUrl", "serve", "initScript", "loginPath" }`; login por
  perfil é da máquina, no `noclaf.user.json` → `"qa": { "roles": { "<perfil>": { "cookie": {
  "name", "path", "command" } } } }` (o `command` imprime o token; nada de senha em arquivo do repo).
  Sem `qa` configurado → o cenário vira `[manual]`; avise.

## 5. Revise

Rode a revisão do diff staged antes do handoff (`/code-review` / a skill `review-changes`).
Trate os achados: conserte o que for seu antes de entregar.

## 6. Finalização

- **SPEC** — entradas datadas no **Registro de decisões** (resolva os OPEN). Decisão
  **transversal** (afeta mais que esta spec) → **escreva o ADR você mesmo**
  (`docs/decisions/<próximo-id>-<slug>.md` a partir de `docs/_templates/adr.md`,
  `status: accepted`) e, se virou regra permanente, adicione uma linha aos **Princípios**
  no `AGENTS.md`. Vire `in-progress → done` quando Tarefas feitas + lint/build verdes;
  critérios que precisam de infra ficam como deploy-time, sem bloquear. **Quando chegar a
  `done`, delete o arquivo de progresso** (a spec + o histórico de commits são o registro
  duradouro); em `in-progress`, mantenha.
- **BUG** — preencha a seção **Correção** (root cause + o que mudou) e vire `open → fixed`.
  **Antes de podar, promova o duradouro:** regra/decisão transversal → escreva o ADR
  e/ou adicione aos Princípios do `AGENTS.md` primeiro (a nota vai ser deletada). Depois
  **pode a nota** (a Correção fica no commit; se o repo mantém arquivo morto de bugs, mova
  pra lá).
- **TICKETS** — capture qualquer decisão duradoura como ADR se for transversal.

**Todos — entrega:** `noclaf verify` verde e **`git add` (STAGE) mas NÃO commit** — o
**`/deliver`** commita, publica e remove o worktree. Diga ao usuário **onde fica o worktree**.
Handoff enxuto: branch + path do worktree, o que mudou (por área), lint/build/testes
rodados + resultado, o que ainda precisa do usuário.

**Disciplina de escopo:** o **Fora de escopo** da spec é autoritativo. Bateu numa lacuna
não coberta, ou a mudança excederia o escopo → PARE e pergunte (anote no progresso). Spec
errada é spec pra corrigir com o usuário, não pra contornar em silêncio.

**Nunca:** implementar spec `draft`/não resolvida ou bug `fixed` sem confirmar; `git
commit`; entregar workaround com o root cause alcançável; renomear identificadores
existentes voltados a dados/usuário pra satisfazer regra de código novo; marcar
done/fixed/critério sem `noclaf verify` verde.
