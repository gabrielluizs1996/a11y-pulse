# ADR 0004 — SQLAlchemy 2.x e PostgreSQL

- **Status:** Aceita
- **Data:** 2026-11-26

## Contexto

O produto terá histórico de auditorias, achados e comparações entre execuções. Isso exige consultas relacionais, integridade de dados e migrações versionadas.

## Decisão

Usar PostgreSQL como banco relacional principal, SQLAlchemy 2.x como ORM/core de acesso e Alembic para migrações. Driver `psycopg` binary. O engine atual inclui `pool_pre_ping` e timeout de conexão de 2 segundos para Postgres.

## Alternativas consideradas

- **SQLite:** útil para testes isolados, mas inadequado para concorrência e evolução multi-usuário do produto.
- **MongoDB:** flexibilidade de schema, mas menos adequado às relações e consultas temporais previstas.
- **Outro ORM Python:** SQLAlchemy é a opção madura e compatível com Alembic.

## Consequências

- Modelos de persistência ficam na infraestrutura; o domínio não herda nem conhece tabelas.
- Migrações passam a fazer parte do fluxo de desenvolvimento desde já, mesmo com um baseline vazio.
- Consultas analíticas de histórico poderão ser feitas no próprio banco, sem serviço adicional.
- Será necessário definir convenções de índices e particionamento quando o volume de execuções crescer.
