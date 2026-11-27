# ADR 0008 — Next.js, Tailwind e testes no frontend

- **Status:** Aceita
- **Data:** 2026-11-26

## Contexto

O frontend precisa de uma base estável para crescer em funcionalidades, com tipagem, testes e acessibilidade desde a fundação. Não há ainda design system nem telas de produto.

## Decisão

Usar Next.js 16 (App Router) com React 19 e TypeScript. Manter Tailwind CSS já presente no projeto gerado, sem introduzir biblioteca visual pesada. Configurar ESLint para correção de problemas, Prettier para formatação, Vitest + Testing Library para testes unitários/componentes e Playwright para E2E com Chromium.

## Alternativas consideradas

- **Vite + React puro:** mais simples, mas abriria mão de rotas, SSR/build do Next.js já adotado no projeto inicial.
- **Component library completa:** aceleraria telas futuras, mas traria estilos e decisões de UX antes do necessário.
- **Jest:** alternativa viável, porém Vitest integra melhor com a configuração ESM/TypeScript adotada.

## Consequências

- A estrutura `app/`, `components/`, `features/` e `lib/` acomoda o crescimento sem reestruturação imediata.
- Acessibilidade é validada por testes de comportamento (link de salto, headings) e por padrões semânticos no layout.
- Playwright fica configurado, mas fora da pipeline padrão por enquanto, para manter o CI rápido.
- Fontes do Google foram removidas do layout para tornar o build reproduzível sem rede; o sistema usa fontes do sistema.
