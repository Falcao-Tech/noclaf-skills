# Dependencies

Ferramentas **externas** ao `@noclaf/cli` que alguns commands precisam em runtime. **Não** vão pra `~/.claude` — o worker instala na máquina; a CLI só as lista no fim do `sync`.

Cada arquivo em `dependencies/` **é** uma dependência declarada — a presença no diretório basta (sem wikilink nem grafo). A CLI lista todas no fim do `sync`/`init` e oferece instalar as que têm instalador estruturado (`npm`/`skills`/`git`); as `manual` só imprimem os passos. O "Usada por" / "Reforça" abaixo é nota pra humano, não liga nada no código.

O campo `skills:` aceita `owner/repo` **ou** `owner/repo/skill` e vira `npx skills add <valor>`. Prefira copiar a skill para `skills/` com `npm run vendor` (ver abaixo); `skills:` fica só para o que não dá para copiar.

O campo `bin:` (opcional) nomeia o binário da ferramenta: se ele já está no PATH, a CLI considera a dependência instalada e não mostra os passos manuais.

## Prioridade local sobre skills.sh

O que declaramos localmente (em `skills/`, `commands/`, `agents/`) **tem prioridade** sobre a mesma skill online — as nossas são *overrides* customizados. Por isso **não** criamos dependency pra skill da skills.sh que já temos local (`caveman`, `handoff`, `grill-me`, `to-tickets`, `implement`, `emil-design-eng`, `review`…). Só puxamos skills da skills.sh que **acrescentam** algo que não temos — tipicamente as que **reforçam as rules**. Ao adicionar uma nova, cheque se já existe um equivalente em `skills/` antes.

## Índice

### Runtime — usadas por commands/skills

- [ponytail](ponytail.md) — engine de scaffolding (plugin de marketplace, install manual). Usada por [init-sdd](../skills/dev/general/init-sdd/SKILL.md).
- [gh](gh.md) — CLI do GitHub (install manual + `gh auth login`). Usada por [to-doc](../skills/dev/general/to-doc/SKILL.md) (spec) + [to-tickets](../skills/dev/general/to-tickets/SKILL.md) pra publicar issues.

### Skills de terceiros copiadas

As skills que reforçam as rules ficam copiadas em `skills/`, na seção da regra que reforçam, e chegam pelo `sync` como as nossas. A lista e a origem estão em `scripts/vendored-skills.json`; `npm run vendor` traz a versão nova de todas, com a licença em `THIRD_PARTY.md`.

- `vercel-react-best-practices` (front-end/general), `vercel-composition-patterns` (front-end/nextjs), `shadcn` (front-end/general), `supabase-postgres-best-practices` (front-end/tanstack-start), `domain-modeling` (back-end/general) e `improve` (general).
