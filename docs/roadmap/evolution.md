# Roadmap evolutivo do A11yPulse

Documento vivo de evolução. Status possíveis: **PLANNED**, **IN_PROGRESS**, **DONE**, **BLOCKED**.

| Etapa | Módulo/tema | Status |
| --- | --- | --- |
| 0 | Fundação do monorepo | DONE |
| 1 | Projects | DONE |
| 2 | Scan Orchestrator | DONE |
| 3 | Accessibility Engine | PLANNED |
| 4 | Findings | PLANNED |
| 5 | Reports | PLANNED |
| 6 | Monitoring | PLANNED |
| 7 | Integrations | PLANNED |
| 8 | AI Assistant | PLANNED |
| 9 | Organization & Access | PLANNED |

> **Limitação de escopo:** verificações automatizadas encontram apenas parte dos problemas de acessibilidade. Testes manuais, avaliação com tecnologias assistivas e participação de pessoas com deficiência continuam necessários em todas as etapas. O produto deve deixar isso explícito em relatórios e interfaces futuros.

---

## Etapa 0 — Fundação do monorepo

- **Status:** DONE
- **Objetivo/problema:** permitir evoluir o produto com segurança, reproduzibilidade e verificações automáticas antes de implementar regras de negócio.
- **Módulos envolvidos:** nenhum módulo de negócio; infraestrutura, qualidade e documentação.
- **Entidades previstas:** nenhuma. Apenas configuração, health check e baseline vazio do Alembic.
- **Dependências:** Python 3.14 + uv, Node 24 + pnpm, Docker Compose v2, GitHub Actions.

### Critérios de aceite

- [x] Monorepo organizado e documentado.
- [x] Frontend Next.js compila e responde HTTP 200 localmente.
- [x] API FastAPI compila e responde HTTP 200 em `/docs`; `/health` implementado.
- [x] Health checks unitários cobrem Postgres, Redis e código de correlação.
- [x] PostgreSQL, Redis, API, worker e web validados via `docker compose up`, com healthchecks aprovados e `GET /health` respondendo 200.
- [x] Configurações e segredos separados por variáveis de ambiente; `.env` ignorado.
- [x] Ruff, Pyright e pytest configurados e executáveis.
- [x] ESLint, Prettier, TypeScript e Vitest configurados e executáveis.
- [x] Playwright configurado com teste smoke de navegação/teclado, executado com Chromium.
- [x] Scripts de desenvolvimento documentados (`Makefile`, `scripts/check.ps1`).
- [x] CI com instalação, lint, formatação, tipos, testes, cobertura e segurança.
- [x] Logging estruturado com timestamp, nível, serviço e correlação.
- [x] Documentação arquitetural, ADRs e roadmap criados.
- [x] Nenhuma funcionalidade de negócio implementada fora do escopo.

### Riscos/pesquisa

- Validar compatibilidade das imagens Docker em outras plataformas.
- Revalidar os healthchecks após alterações em `compose.yaml`, Dockerfiles ou imagens base.
- Revisar versões de dependências periodicamente com `pip-audit`.

---

## Etapa 1 — Projects

- **Status:** DONE (2026-11-26)
- **Objetivo/problema:** responder “o que será monitorado?” com cadastro de projetos, aplicações e URLs monitoradas, permitindo organizar auditorias futuras.
- **Progresso:** PRs 1–6 concluídos em 2026-11-26: domínio puro, casos de uso/portas, persistência com Alembic, API versionada em `/api/v1/projects`, telas acessíveis de listagem/cadastro e documentação/validação final. 80 testes no backend, 23 no frontend e 5 E2E.
- **Módulos envolvidos:** `projects`.
- **Entidades previstas:** `Project`, `Application`, `MonitoredUrl`, `UrlEnvironment`.
- **Dependências:** Etapa 0; tabelas e migração Alembic; rotas de CRUD; testes de validação de URL; eventual isolamento por organização na Etapa 9.
- **Plano detalhado:** [Etapa 1 — Projects](step-1-projects.md).
- **Critérios de aceite:**
  - [x] Migração cria tabelas sem dados de negócio prévios (`0002_projects`, com downgrade simétrico).
  - [x] API expõe criação, listagem, leitura, atualização e inativação com validação em `/api/v1/projects`.
  - [x] Regras de domínio (nome único por projeto, URL válida) ficam em `domain/projects`.
  - [x] Testes cobrem casos de uso e endpoints com banco de teste isolado (repositório falso e SQLite em memória).
  - [x] Frontend tem rotas mínimas e acessíveis para listar/cadastrar, sem dashboard analítico.
- **Riscos/pesquisa:** validação de URL e prevenção de SSRF, decidida na [ADR 0010](../decisions/0010-politica-url-ssrf.md) e implementada no domínio; a revalidação imediatamente antes do fetch continua sendo pré-requisito das Etapas 2–3. Versionamento e prefixo `/api/v1` foram decididos na [ADR 0009](../decisions/0009-versionamento-e-prefixo-api.md). A ausência de autenticação até a Etapa 9 é explícita: os dados locais são globais e a interface não simula RBAC.

## Etapa 2 — Scan Orchestrator

- **Status:** DONE (2026-11-27)
- **Objetivo/problema:** criar, enfileirar e acompanhar auditorias sem bloquear requisições HTTP.
- **Progresso:** PRs 1–6 concluídos em 2026-11-27: domínio puro, casos de uso/portas, persistência com `0003_scans`, Celery/worker com retry e correlação, API versionada em `/api/v1/scans` e documentação/validação final. 157 testes no backend.
- **Módulos envolvidos:** `scans`, integração com `projects`.
- **Entidades implementadas:** `ScanRequest`, `Scan`, `ScanStatus`, `ScanJob`, `ScanTarget`, `ScanExecutionResult`.
- **Dependências:** Etapa 1; Redis/Celery; contrato de payload entre API e worker; política de retry.
- **Plano detalhado:** [Etapa 2 — Scan Orchestrator](step-2-scan-orchestrator.md).
- **Critérios de aceite:**
  - [x] API cria um Scan em `queued` e publica job no broker com identificador de correlação (`POST /api/v1/scans`).
  - [x] Transições de status são explícitas e testadas (`queued`, `running`, `completed`, `failed`); estados terminais não transicionam.
  - [x] Worker recebe o job e delega a execução a `RunScan`/`FailScan`, sem lógica de negócio na tarefa.
  - [x] Reenvio do mesmo job não duplica Scan (idempotência por `job_id`, `uuid5` quando há chave).
  - [x] Logs de duração e falha usam `structlog` com `correlation_id`, `job_id` e `scan_id`.
  - [x] `GET /api/v1/scans` e `GET /api/v1/scans/{id}` permitem acompanhar o status.
- **Riscos/pesquisa:** timeouts, concorrência, ordem de eventos e estratégia de retry/backoff, decididos nas [ADR 0011](../decisions/0011-idempotencia-e-payload-do-job.md) e [ADR 0012](../decisions/0012-retry-e-observabilidade-do-worker.md). A URL é revalidada no domínio antes da execução conforme [ADR 0010](../decisions/0010-politica-url-ssrf.md); a checagem do endereço resolvido continua na Etapa 3. O executor desta etapa é `NoOpScanExecutor` (`checks_executed=0`): nenhuma auditoria é fingida. Não há crawler, achados, relatórios, agendamento, alertas, autenticação ou UI de auditoria.

## Etapa 3 — Accessibility Engine

- **Status:** PLANNED
- **Objetivo/problema:** executar verificações automatizáveis de acessibilidade com Playwright e axe-core em páginas já conhecidas.
- **Módulos envolvidos:** `accessibility`, consumo de `scans`.
- **Entidades previstas:** `EngineRun`, `CheckResult`, `Evidence`, `BrowserSession`.
- **Dependências:** Etapa 2; runtime de navegadores; versão fixada de axe-core; URLs monitoradas.
- **Critérios de aceite:**
  - Execução contra um conjunto fixo de páginas de teste produz resultados determinísticos.
  - Resultados brutos incluem seletor, contexto, regra avaliada e evidência mínima.
  - Timeouts e falhas de navegação são registrados sem derrubar o worker.
  - O relatório deixa claro que a análise automatizada é parcial.
- **Riscos/pesquisa:** falsos positivos/negativos, conteúdo dinâmico, custo de navegadores, atualização de regras do axe-core. Descoberta automática de rotas (crawler) fica para depois desta etapa.

## Etapa 4 — Findings

- **Status:** PLANNED
- **Objetivo/problema:** transformar resultados brutos em achados normalizados, classificados e comparáveis entre execuções.
- **Módulos envolvidos:** `findings`, `accessibility`.
- **Entidades previstas:** `Finding`, `Severity`, `WcagCriterion`, `FindingFingerprint`, `Evidence`.
- **Dependências:** Etapa 3; taxonomia de severidade; mapeamento para critérios WCAG; persistência no Postgres.
- **Critérios de aceite:**
  - Resultados do engine são normalizados em um formato único, independente da versão do axe-core.
  - Regras de severidade ficam no domínio e são testadas isoladamente.
  - Deduplicação usa uma impressão digital estável e tolera pequenas mudanças de DOM.
  - Evidências são associadas ao achado e legíveis em relatórios futuros.
- **Riscos/pesquisa:** estabilidade do fingerprint, evolução da taxonomia e necessidade de revisão humana antes de classificações sensíveis.

## Etapa 5 — Reports

- **Status:** PLANNED
- **Objetivo/problema:** entregar histórico, indicadores e comparação entre execuções para apoiar priorização.
- **Módulos envolvidos:** `reports`, `findings`, `projects`.
- **Entidades previstas:** `Report`, `ReportSnapshot`, `Metric`, `ScanComparison`.
- **Dependências:** Etapas 1 e 4; consultas temporais no Postgres; contratos de saída estáveis.
- **Critérios de aceite:**
  - Relatório de um Scan lista achados, severidade e evidências.
  - Comparação entre duas execuções mostra novos, resolvidos e persistentes.
  - Indicadores têm definição documentada e testes de cálculo.
  - Interface futura é acessível: headings, tabelas com legendas e sem dependência exclusiva de cor.
- **Riscos/pesquisa:** definição de indicadores confiáveis, desempenho de consultas históricas e comunicação clara de limitações automatizadas.

## Etapa 6 — Monitoring

- **Status:** PLANNED
- **Objetivo/problema:** detectar regressões ao longo do tempo e avisar equipes sem exigir consulta manual ao produto.
- **Módulos envolvidos:** `monitoring`, `scans`, `reports`, `integrations` (alertas).
- **Entidades previstas:** `Schedule`, `RegressionRule`, `Baseline`, `Alert`, `AlertEvent`.
- **Dependências:** Etapas 2 e 5; agendamento recorrente; configuração de canais de alerta.
- **Critérios de aceite:**
  - Agendamento cria execuções recorrentes com timezone definido e deduplicação.
  - Regressão é detectada por comparação com baseline explícito, não por magnitude arbitrária.
  - Alertas são deduplicados, têm contexto do Scan e podem ser silenciados.
  - Ruído é medido com execuções de referência antes de habilitar notificações reais.
- **Riscos/pesquisa:** fadiga de alertas, instabilidade de páginas de terceiros e escolha de janelas de comparação.

## Etapa 7 — Integrations

- **Status:** PLANNED
- **Objetivo/problema:** levar o resultado ao fluxo de desenvolvimento, especialmente GitHub e GitHub Actions.
- **Módulos envolvidos:** `integrations`, `scans`, `reports`.
- **Entidades previstas:** `Integration`, `GithubCheckRun`, `WebhookEvent`, `CiTrigger`.
- **Dependências:** Etapas 2 e 5; contratos estáveis; segredos de CI; decisões de autenticação da Etapa 9 ou tokens específicos de integração.
- **Critérios de aceite:**
  - GitHub Action de exemplo dispara uma auditoria e aguarda o resultado.
  - Check run/status publicado com link para relatório e contagem de achados por severidade.
  - Segredos nunca aparecem em logs; permissões são mínimas e documentadas.
  - Falhas de integração não impedem a execução local do produto.
- **Riscos/pesquisa:** rate limits, permissões de GitHub Apps versus tokens pessoais e segurança de webhooks.

## Etapa 8 — AI Assistant

- **Status:** PLANNED
- **Objetivo/problema:** ajudar a interpretar achados e sugerir correções, reduzindo o esforço de triagem sem substituir revisão humana.
- **Módulos envolvidos:** `ai`, `findings`, `reports`.
- **Entidades previstas:** `Suggestion`, `PromptVersion`, `Review`, `AiEvaluation`.
- **Dependências:** Etapa 4; política de privacidade de dados; provedor de modelo; conjunto de avaliação.
- **Critérios de aceite:**
  - Sugestões citam o achado, o critério WCAG relacionado e o trecho de código/contexto usado.
  - Nenhuma sugestão é aplicada automaticamente: revisão humana é obrigatória.
  - Prompts e versões do modelo são registrados para auditoria.
  - Conjunto de avaliação mede precisão, falsas recomendações e viés antes de liberar uso amplo.
- **Riscos/pesquisa:** alucinações, vazamento de código, custo, viés e expectativa incorreta de que IA substitua testes manuais.

## Etapa 9 — Organization & Access

- **Status:** PLANNED
- **Objetivo/problema:** suportar organizações, usuários, RBAC, auditoria e isolamento multi-tenant sem reescrever regras de negócio.
- **Módulos envolvidos:** todas as etapas anteriores passam por revisão de isolamento.
- **Entidades previstas:** `Organization`, `User`, `Membership`, `Role`, `Permission`, `AuditEvent`.
- **Dependências:** decisão de provedor de identidade (novo ADR); estratégia de migração com dados existentes; filtragem por tenant em consultas e jobs.
- **Critérios de aceite:**
  - Permissões são aplicadas na camada de aplicação e nas consultas, não apenas na interface.
  - Testes automatizados provam que dados de uma organização não vazam para outra.
  - Ações sensíveis geram eventos de auditoria com ator, timestamp e contexto.
  - Estratégia de adoção para instalações existentes está documentada e testada.
- **Riscos/pesquisa:** adaptação tardia de tenancy, escolha de IdP, migração de dados e complexidade de RBAC.
