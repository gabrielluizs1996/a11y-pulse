# ADR 0002 — Modular Monolith no backend

- **Status:** Aceita
- **Data:** 2026-11-26

## Contexto

O domínio ainda será descoberto. Criar microservices agora exigiria contratos de rede, deploy independente e observabilidade distribuída antes de existirem regras de negócio estáveis. Ainda assim, auditorias assíncronas exigem um processo de execução separado da API.

## Decisão

Implementar um Modular Monolith em Python, organizado por Clean Architecture (`domain`, `application`, `infrastructure`, `presentation`). O worker será um processo executável separado que compartilha o mesmo código de domínio e aplicação.

## Alternativas consideradas

- **Microservices por domínio:** prematuro; aumentaria complexidade operacional sem benefício imediato.
- **Monolith com tudo em uma única camada:** simples no início, mas acoplaria regras a FastAPI/SQLAlchemy e dificultaria testes.
- **Serviços serverless:** exigiria infraestrutura cloud, fora de escopo.

## Consequências

- Um único deploy de API e um entrypoint de worker reduzem custo operacional.
- Módulos futuros podem ser extraídos com menos risco porque as dependências já apontam para dentro.
- É necessário revisar importações para garantir que o domínio permaneça livre de frameworks.
- Limites entre módulos são convenções de código, não fronteiras de rede; exigem revisão disciplinada.
