# Skills · dev

Pra escrever, revisar e projetar código. Agrupadas por **stack** — a pasta é organização, não muda a invocação.

## general — agnóstico de stack

- [caveman](general/caveman/SKILL.md) — resposta ultra-comprimida (~75% menos tokens).
- [council](general/council/SKILL.md) — conselho de 5 lentes que mata concordância fácil numa decisão.
- [dsa-optimization](general/dsa-optimization/SKILL.md) — otimiza estruturas de dados e algoritmos: escolhe a estrutura por operação (inclusive híbridos), decide entre escalar ou trocar o algoritmo e valida com stress test e benchmark. Referências por tema em [references/](general/dsa-optimization/references/).
- [drytify](general/drytify/SKILL.md) — acha e remove duplicação real de código (DRY com bom senso).
- [get-prompt](general/get-prompt/SKILL.md) — pedido, tarefa do NOS ou issue → prompt pra IA que escreve o código (Lovable, Bolt, Codex…), com reuso, NÃO FAÇA, critérios e testes; depois revisa a entrega. Contrato do projeto no `AGENTS.md`/`CLAUDE.md`.
- [grill-me](general/grill-me/SKILL.md) — te sabatina sobre um plano/design até resolver cada decisão.
- [improve](general/improve/SKILL.md) — audita o código como consultor e gera planos para outro agente executar (copiada de shadcn/improve).
- [handoff](general/handoff/SKILL.md) — compacta a conversa num doc de continuidade pra outro agente.
- [init-sdd](general/init-sdd/SKILL.md) — monta a estrutura SDD (`docs/`, templates, `AGENTS.md`) no repo; ao analisar, semeia specs em `draft` e ADRs em `proposed`. Templates em [templates/](general/init-sdd/templates/).
- [new-boilerplate](general/new-boilerplate/SKILL.md) — registra um repo como boilerplate do `init` (ponteiro `BOILERPLATE.md`) a partir do link.
- [pr-review](general/pr-review/SKILL.md) — review de PR com veredito e severidade (skill do Lorem, revisor do turno da noite).
- [review-changes](general/review-changes/SKILL.md) — review de qualidade/limpeza do diff (não caça bug).
- [to-briefing](general/to-briefing/SKILL.md) — vira um briefing/questionário em Markdown pra outra pessoa (cliente, PM, outro time) preencher.
- [to-doc](general/to-doc/SKILL.md) — cria um doc do SDD (spec/bug/adr) e para. Status por tipo: spec `draft | ready | in-progress | done` · bug `open | fixed` · adr `proposed | accepted | superseded`. Padrões por tipo: [SPEC](general/to-doc/SPEC-PATTERN.md) · [BUG](general/to-doc/BUG-PATTERN.md) · [ADR](general/to-doc/ADR-PATTERN.md).
- [to-qa](general/to-qa/SKILL.md) — monta o card do QA humano a partir do Roteiro de QA (reconciliado com a entrega) e registra o resultado (done / rejected + bug).
- [to-tickets](general/to-tickets/SKILL.md) — fatia spec/plano/conversa em tickets tracer-bullet (DAG); publica local ou NOS + GitHub. Padrões em [TICKET-PATTERNS](general/to-tickets/TICKET-PATTERNS.md).
- [wait-what](general/wait-what/SKILL.md) — reexplica a última mensagem em português técnico simplificado (ASD-STE100 adaptado).
- [zoom-out](general/zoom-out/SKILL.md) — sobe um nível de abstração e mapeia módulos/callers.

## front-end

- [animation-vocabulary](front-end/general/animation-vocabulary/SKILL.md) — glossário reverso: descrição vaga → termo exato de motion.
- [emil-design-eng](front-end/general/emil-design-eng/SKILL.md) — filosofia de polish de UI e craft (Emil Kowalski).
- [review-animations](front-end/general/review-animations/SKILL.md) — revisa código de animation contra uma régua alta de craft.
- [better-interface](front-end/general/better-interface/SKILL.md): Revisão de interface multidisciplinar, invocada pelo usuário, que coordena todas as skills abaixo.
- [better-ui](front-end/general/better-ui/SKILL.md): Detalhes de design engineering que deixam interfaces polidas: border radius, sombras, animações e microinterações.
- [better-typography](front-end/general/better-typography/SKILL.md): Tipografia web, da escolha das fontes ao espaçamento, quebra de linha e acessibilidade.
- [better-colors](front-end/general/better-colors/SKILL.md): Espaço de cor OKLCH: geração de paletas, contraste, tratamento de gamut e temas.
- [better-accessibility](front-end/general/better-accessibility/SKILL.md): Estados de foco, suporte a teclado, ARIA, formulários, leitores de tela, áreas de toque e movimento.
- [better-layout](front-end/general/better-layout/SKILL.md): Estrutura de layout, agrupamento, alinhamento, ordem de leitura, divulgação progressiva e breakpoints adaptativos.
- [better-writing](front-end/general/better-writing/SKILL.md): UX writing e textos de interface, de rótulos de botões a erros, configurações e estados vazios.
- [vercel-react-best-practices](front-end/general/vercel-react-best-practices/SKILL.md) — performance de React e Next.js (copiada da Vercel).
- [shadcn](front-end/general/shadcn/SKILL.md) — componentes e projetos shadcn/ui (copiada do shadcn/ui).
- [vercel-composition-patterns](front-end/nextjs/vercel-composition-patterns/SKILL.md) — padrões de composição de componentes React (copiada da Vercel; stack nextjs).
- [supabase-postgres-best-practices](front-end/tanstack-start/supabase-postgres-best-practices/SKILL.md) — Postgres e RLS no Supabase (copiada do Supabase; stack tanstack-start).

## back-end

- [domain-modeling](back-end/general/domain-modeling/SKILL.md) — modelagem de domínio (copiada de mattpocock/skills).

## mobile

Vazio — skills de iOS/Android/React Native entram aqui.
