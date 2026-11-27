# Infraestrutura Docker local

Os arquivos de execução ficam na raiz do repositório:

- [`compose.yaml`](../../compose.yaml): PostgreSQL, Redis, API, worker e web;
- [`apps/api/Dockerfile`](../../apps/api/Dockerfile): imagem Python com `uv` e a aplicação;
- [`apps/web/Dockerfile`](../../apps/web/Dockerfile): build e execução do Next.js;
- `.dockerignore` na raiz e em `apps/api`: reduzem o contexto de build.

## Serviços

| Serviço | Função | Healthcheck |
| --- | --- | --- |
| `postgres` | Banco relacional | `pg_isready` |
| `redis` | Broker/cache e backend de resultados Celery | `redis-cli ping` |
| `api` | API HTTP FastAPI | `GET /health` |
| `worker` | Processo Celery separado | sem healthcheck dedicado nesta fase |
| `web` | Next.js em modo produção | `fetch` HTTP interno |

Volumes nomeados preservam dados de Postgres e Redis entre `docker compose down` e `docker compose up`. Use `docker compose down -v` apenas quando quiser descartar os dados locais.

O worker não possui healthcheck próprio agora porque não há tarefas de negócio; sua conexão com o broker é validada indiretamente pelo health check da API e pelos logs do processo.
