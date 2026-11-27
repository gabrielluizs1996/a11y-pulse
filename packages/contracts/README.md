# packages/contracts

Este pacote documenta a estratégia de contratos compartilhados entre frontend e backend. Nenhum código é gerado nesta fase.

## Estratégia

1. **Fonte única de verdade:** os modelos de entrada/saída da API são definidos no backend com Pydantic e publicados como OpenAPI em `/openapi.json` e `/docs`. O frontend não mantém um esquema paralelo.
2. **Versionamento:** rotas de produto usam o prefixo `/api/v1` ([ADR 0009](../../docs/decisions/0009-versionamento-e-prefixo-api.md)). Mudanças incompatíveis exigem `/api/v2`; mudanças compatíveis seguem na mesma versão. `/health` fica fora do prefixo por ser sonda operacional.
3. **Tipagem no frontend:** `apps/web/src/lib/projects.ts` contém um cliente HTTP fino e tipos alinhados ao contrato de `projects`. A geração automática a partir do OpenAPI será introduzida quando houver mais módulos estáveis; hoje o alinhamento é verificado por testes de API e E2E.
4. **Enums compartilhados:** `UrlEnvironment` usa valores estáveis (`production`, `staging`, `development`) em `str`/varchar com CHECK no banco e validação no domínio e no formulário.
5. **Erros:** o contrato de erro é previsível — `400` para regra de domínio violada, `404` para ausência, `409` para conflito de nome/URL. Detalhes internos não são expostos.
6. **Validação futura:** a CI deverá comparar o schema publicado com os tipos usados pelo frontend quando a geração for adotada.

## Decisão atual

Não há pacote npm nem geração automática agora. O diretório existe para tornar explícita a direção arquitetural e evitar que contratos sejam inventados separadamente em cada aplicação.
