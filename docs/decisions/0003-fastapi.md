# ADR 0003 — FastAPI como API HTTP

- **Status:** Aceita
- **Data:** 2026-11-26

## Contexto

A API precisará expor operações CRUD e consultas para o frontend, com validação de entrada e documentação automática. Também precisa de um health check confiável e de um ponto claro para middlewares de correlação.

## Decisão

Usar FastAPI com Pydantic para schemas de transporte e Uvicorn como servidor ASGI. A criação da aplicação fica em `presentation/app.py`; `main.py` apenas compõe configuração e aplicação.

## Alternativas consideradas

- **Flask:** ecossistema maduro, mas sem validação e OpenAPI nativos.
- **Django REST Framework:** mais estrutura do que o necessário e acoplamento maior a um ORM específico.
- **API direta em ASGI/Starlette:** mais controle, porém exigiria reimplementar validação e documentação.

## Consequências

- OpenAPI passa a ser gerado a partir dos schemas, apoiando a estratégia de contratos do ADR sobre contratos.
- Testes podem usar `TestClient` sem subir um servidor real.
- Middlewares baseados em Starlette exigem cuidado para não transportar regras de negócio.
- Assinaturas de endpoints devem permanecer finas, delegando casos de uso à camada de aplicação.
