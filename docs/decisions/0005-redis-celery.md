# ADR 0005 — Redis e Celery para processamento assíncrono

- **Status:** Aceita
- **Data:** 2026-11-26

## Contexto

Auditorias de acessibilidade envolvem navegação com Playwright, podem demorar e não devem bloquear requisições HTTP. Também é desejável armazenar resultados de tarefas e usar cache no futuro.

## Decisão

Usar Redis como broker e backend de resultados e Celery para tarefas assíncronas. O worker é um processo separado que compartilha o código da aplicação. Nesta entrega existe apenas uma tarefa técnica de verificação (`a11ypulse.ping`), sem lógica de negócio.

## Alternativas consideradas

- **Threads ou BackgroundTasks do FastAPI:** simples, mas sem persistência de fila, retry ou workers independentes.
- **RQ:** mais leve, porém com menos recursos de agendamento e roteamento.
- **Fila gerenciada em cloud:** fora de escopo e exigiria credenciais/infraestrutura externa.

## Consequências

- O ambiente local precisa de Redis para que o worker e o health check funcionem.
- Tarefas futuras devem permanecer finas e delegar aos casos de uso da aplicação.
- Configuração de retry, timeouts, concorrência e filas por prioridade será definida junto com o Scan Orchestrator.
- Resultados de tarefas no Redis não substituem persistência de domínio no PostgreSQL.
