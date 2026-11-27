# ADR 0001 — Monorepo

- **Status:** Aceita
- **Data:** 2026-11-26

## Contexto

O produto terá frontend, backend, workers, contratos compartilhados e infraestrutura local. Ainda não há equipes independentes ou necessidade de versionamento separado entre essas partes.

## Decisão

Adotar um único repositório com diretórios explícitos por responsabilidade: `apps/api`, `apps/web`, `packages/contracts`, `infra`, `docs`, `scripts` e `.github`.

## Alternativas consideradas

- **Repositórios separados por aplicação:** daria autonomia de release, mas aumentaria o custo de sincronizar contratos e mudanças cross-cutting neste estágio inicial.
- **Um único projeto sem separação clara:** mais simples no começo, mas dificultaria a evolução para módulos de domínio e para o worker.

## Consequências

- Mudanças que atravessam camadas são visíveis em um único PR.
- Ferramentas e padrões são configurados uma vez e replicados de forma consistente.
- O repositório exigirá disciplina para manter limites entre aplicações e evitar importações indevidas.
- Separação de deploy por serviço terá que ser introduzida explicitamente no futuro, se necessária.
