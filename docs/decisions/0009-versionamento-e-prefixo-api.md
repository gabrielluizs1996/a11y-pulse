# ADR 0009 — Prefixo versionado para a API de produto

- **Status:** Aceita
- **Data:** 2026-11-26

## Contexto

A fundação expõe `GET /health`, usado por orquestradores e healthchecks do Compose. A Etapa 1 introduz as primeiras rotas de produto (`projects`) que serão consumidas pelo frontend. Se o contrato mudar, o frontend não pode quebrar silenciosamente junto com a API.

## Decisão

- Rotas de produto usam o prefixo `/api/v1`. A primeira é `/api/v1/projects`.
- `GET /health` permanece sem versão e sem prefixo: é uma sonda operacional, não um contrato de produto.
- Cada módulo registra seu próprio `APIRouter` com `tags`; a versão fica no prefixo do router, não repetida em cada endpoint.
- O OpenAPI gerado pelo FastAPI é a fonte da verdade do contrato. `packages/contracts` documenta a estratégia, sem duplicar esquemas manualmente.
- Quebras de compatibilidade exigem um novo prefixo (`/api/v2`); mudanças compatíveis podem seguir no mesmo prefixo.

## Alternativas consideradas

- **Sem versionamento:** simplifica a URL, mas não oferece caminho de migração para o frontend quando o contrato evoluir.
- **Versionar também `/health`:** obrigaria a atualizar sondas e Compose junto com cada versão de API, sem benefício para o produto.
- **Versionamento por header:** menos visível e mais difícil de depurar; o prefixo é explícito em logs, testes e OpenAPI.

## Consequências

- O frontend passa a usar `NEXT_PUBLIC_API_BASE_URL` + `/api/v1`.
- Testes de API e o OpenAPI devem verificar o prefixo desde já.
- Publicar uma v2 exigirá manter a v1 até que os consumidores migrem.
