# Desenvolvimento

Guia prático para trabalhar no monorepo. Os comandos abaixo assumem que você já copiou `.env.example` para `.env` e possui as ferramentas listadas no [README da raiz](../../README.md).

## Padrões de código

### Backend (Python)

- Ruff é o lint e o formatador: 100 colunas, `target-version = py314`, regras `E`, `F`, `I`, `UP`, `B` e `SIM`.
- Pyright roda em modo `standard`. Todo código novo deve passar sem erros.
- Use type hints em funções e métodos públicos. Evite `Any` quando um tipo específico for possível.
- `domain` não importa FastAPI, SQLAlchemy, Celery, Redis ou Pydantic Settings.
- `application` define casos de uso e portas; `infrastructure` implementa portas; `presentation` trata HTTP.
- Uma tarefa Celery deve ser fina e chamar um caso de uso, nunca conter regras de negócio.
- Funcionalidades novas devem vir acompanhadas de testes na camada apropriada.

### Frontend (TypeScript/Next.js)

- ESLint verifica problemas de código; Prettier formata. Não crie regras de estilo duplicadas.
- Componentes usam TypeScript estrito e nomes descritivos.
- Prefira HTML semântico: `main`, `nav`, `section`, `h1` único por página, ordem de headings coerente.
- Link de salto, foco visível e estados compreensíveis fazem parte da definição de pronto.
- Não introduza biblioteca visual pesada sem ADR específico.
- Rotas em `src/app`, componentes reutilizáveis em `src/components`, funcionalidades em `src/features`, utilitários em `src/lib`.

## Convenções de nomenclatura

| Item | Convenção | Exemplo |
| --- | --- | --- |
| Módulos/variáveis/funções Python | `snake_case` | `create_db_engine` |
| Classes Python | `PascalCase` | `ScanStatus` |
| Arquivos Python | `snake_case` | `health.py` |
| Diretórios de domínio | singular para camadas, plural para módulos | `domain/projects/` |
| Componentes React | `PascalCase` | `StatusList` |
| Arquivos TS/TSX | `kebab-case` | `foundation-overview.tsx` |
| Testes unitários | `*.test.ts(x)` | `skip-link.test.tsx` |
| Testes E2E | `*.spec.ts` | `home.spec.ts` |
| Commits | Conventional Commits | `feat(projects): adicionar caso de uso` |
| Branches | `tipo/descricao-curta` | `feat/scan-orchestrator` |

Use `pt-BR` para documentação e mensagens voltadas a pessoas; termos técnicos podem permanecer em inglês quando forem mais precisos.

## Estratégia de branches e commits

- `main` é a branch de integração. Não commite diretamente nela.
- Crie branches curtas a partir de `main`: `feat/...`, `fix/...`, `docs/...`, `chore/...`, `refactor/...`.
- Um PR deve conter uma mudança coesa, com testes e documentação quando aplicável.
- Commits seguem Conventional Commits: `feat:`, `fix:`, `docs:`, `chore:`, `refactor:`, `test:`, `build:`, `ci:`.
- A CI precisa passar antes do merge. Mudanças de dependência exigem justificativa na descrição do PR.

## Como adicionar dependências

Backend:

```powershell
cd apps/api
uv add fastapi            # runtime
uv add --dev ruff         # desenvolvimento
```

Commitar `pyproject.toml` e `uv.lock` juntos. Para remover: `uv remove <pacote>`.

Frontend:

```powershell
pnpm --filter @a11ypulse/web add <pacote>
pnpm --filter @a11ypulse/web add -D <pacote>
```

Commitar `package.json` e `pnpm-lock.yaml` juntos. Não edite o lockfile manualmente. No Windows, substitua `pnpm` por `pnpm.cmd` se necessário.

Antes de adicionar, verifique se a ferramenta já existe no projeto. Duplicar responsabilidades (por exemplo, dois formatadores) exige ADR.

## Como criar e executar testes

Backend:

```powershell
cd apps/api
uv run pytest                         # todos com cobertura
uv run pytest tests/scans -q -o addopts=""  # fatia em desenvolvimento, sem gate global
uv run pytest tests/test_health.py -q -o addopts="" # arquivo específico
uv run pytest -k request_id -o addopts=""  # filtro por nome
```

- Cobertura mínima configurada: 80% (`pytest-cov`). O gate só é satisfeito pela suíte completa; execuções parciais devem usar `-o addopts=""`.
- Use `monkeypatch` para isolar integrações; testes não devem exigir Postgres/Redis em execução.
- Testes de health check devem mockar `check_postgres` e `check_redis`.

Frontend:

```powershell
pnpm test                 # Vitest em modo não interativo
pnpm test:watch           # durante o desenvolvimento
pnpm exec playwright install chromium  # primeira vez
pnpm test:e2e             # Playwright (reaproveita ou sobe o Next.js)
```

- Testes unitários usam Vitest + Testing Library e ficam em `src/**/*.test.tsx`.
- Prefira consultas por papel ou texto acessível (`getByRole`, `getByText`) em vez de seletores de implementação.
- E2E fica em `e2e/*.spec.ts` e cobre navegação, foco por teclado e o fluxo de criação de projetos com a API do Compose.
- Páginas assíncronas não são testadas no Vitest (Server Components assíncronos não são suportados); extraia a apresentação para componentes síncronos e cubra a página via E2E.

## Como adicionar um novo módulo de domínio

Crie diretórios apenas quando houver código real. Para um módulo `projects`:

```text
apps/api/src/a11ypulse/domain/projects/         # entidades, enums, regras
apps/api/src/a11ypulse/application/projects/    # casos de uso e portas
apps/api/src/a11ypulse/infrastructure/projects/ # adaptadores SQLAlchemy etc.
apps/api/src/a11ypulse/presentation/projects/   # routers e schemas Pydantic
apps/api/tests/projects/                        # testes do módulo
```

Passos recomendados:

1. Descrever as regras no domínio e escrever testes primeiro.
2. Definir portas na aplicação (por exemplo, `ProjectRepository`).
3. Implementar a porta na infraestrutura e registrá-la na composição de dependências.
4. Expor rotas em `presentation` com schemas de entrada/saída.
5. Criar migração Alembic quando houver persistência.
6. Abrir PR com testes de cada camada relevante e documentação de contrato, se aplicável.

## Como executar migrações

```powershell
cd apps/api
uv run alembic revision -m "cria tabela projects"
uv run alembic upgrade head
uv run alembic downgrade -1
uv run alembic current
uv run alembic history
```

- A URL é lida de `DATABASE_URL` via `get_settings()` em `alembic/env.py`.
- Para autogeração (`--autogenerate`), os modelos precisam estar importados em `env.py` via metadata; `env.py` já importa `infrastructure.projects.models` e `infrastructure.scans.models`.
- Nunca edite uma migração já aplicada em ambientes compartilhados; crie uma nova revisão.
- `0001_baseline` não cria tabelas de negócio; `0002_projects` cria `projects`, `applications` e `monitored_urls`; `0003_scans` cria `scans` com `UNIQUE(job_id)` e `CHECK(status)`.
- O container da API executa `alembic upgrade head` antes do `uvicorn`; o worker apenas consome mensagens.
- Validação manual recomendada antes de fechar um PR com migração: `upgrade head → downgrade base → upgrade head`.

## Como investigar erros no ambiente local

| Sintoma | Verificação |
| --- | --- |
| `GET /health` retorna 503 | Veja `checks` no JSON e `docker compose logs api`; confirme `postgres`/`redis` com `docker compose ps`. |
| API não inicia no host | Confirme `.env` na raiz ou variáveis exportadas; `DATABASE_URL` e `REDIS_URL` são obrigatórias. |
| `pnpm.ps1` bloqueado no PowerShell | Use `pnpm.cmd` ou `powershell -ExecutionPolicy Bypass -File scripts/check.ps1`. |
| Lockfile recusado no CI | Rode `pnpm install` e comite `pnpm-lock.yaml`; nunca use `--no-frozen-lockfile` no CI. |
| Pyright não encontra módulos | Rode `uv sync --project apps/api` e verifique `venvPath`/`venv` em `pyproject.toml`. |
| `uv run pyright` bloqueado no Windows | Use `uv run python -m pyright` (o usado por `scripts/check.ps1`). |
| `/projects` não carrega no Compose | Confira `docker compose logs web` e se `NEXT_PUBLIC_API_BASE_URL` aponta para `http://api:8000` dentro do container. |
| Porta 3000/5432/6379 ocupada | Ajuste os mapeamentos em `compose.yaml` ou encerre o processo conflitante. |
| Dados locais inconsistentes | `docker compose down -v` recria os volumes do zero (apaga dados). |
| Worker não consome mensagens | Confira `redis-cli ping`, logs do worker e se `REDIS_URL` aponta para o serviço correto. |
| Playwright falha por navegador ausente | Execute `pnpm exec playwright install chromium`. |
| Build Next.js falha após mudança de config | Limpe `.next` e rode `pnpm --filter @a11ypulse/web build` novamente. |

Para verificações completas antes de abrir um PR:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check.ps1
# ou com make:
make check
```
