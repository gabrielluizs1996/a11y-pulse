# ADR 0007 — Gerenciamento de dependências e workspace

- **Status:** Aceita
- **Data:** 2026-11-26

## Contexto

O monorepo contém um ecossistema Python e um Node. É necessário reproduzir instalações com lockfile, sem misturar ferramentas ou duplicar configuração de workspace.

## Decisão

- Python é gerenciado por `uv`, com `apps/api/pyproject.toml` e `apps/api/uv.lock` como fonte de verdade.
- Node é gerenciado por `pnpm`, com `package.json`, `pnpm-lock.yaml` e `pnpm-workspace.yaml` na raiz.
- O workspace pnpm existe para manter scripts e futuros pacotes TypeScript em um único lugar; Python permanece isolado e não é um pacote do workspace.
- Lockfiles são versionados; mudanças de dependência exigem justificativa no PR.

## Alternativas consideradas

- **npm/yarn no frontend:** funcionariam, mas o time já usa pnpm e o workspace facilita scripts e futuros pacotes compartilhados.
- **Poetry/Pipenv no backend:** não apresentam vantagem sobre `uv` em velocidade e resolução de lock.
- **Um único gerenciador para tudo:** não existe uma ferramenta que substitua bem `uv` e pnpm simultaneamente neste contexto.

## Consequências

- Instalação é rápida e determinística nos dois ecossistemas.
- A raiz não contém dependências Python; `uv run --project apps/api` é usado nos scripts.
- Configurações de workspace existem apenas na raiz; arquivos duplicados gerados pelo `create-next-app` foram removidos.
- Contribuidores precisam conhecer dois comandos de instalação, documentados no README.
