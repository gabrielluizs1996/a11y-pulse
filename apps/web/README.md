# @a11ypulse/web

Frontend do A11yPulse em Next.js 16, React 19 e TypeScript. A Etapa 1 entrega duas rotas de produto: `/projects` (listagem) e `/projects/new` (cadastro). A home continua técnica e apenas aponta para a listagem; não há dashboard analítico.

## Rotas e estrutura

- `src/app/projects/page.tsx`: tabela semântica com `<caption>` e `<th scope="col">`, estado vazio e link “Novo projeto”. A busca e `searchParams` ficam dentro de `<Suspense>` por causa de `cacheComponents: true`.
- `src/app/projects/new/page.tsx`: página do formulário com `<main id="conteudo">`.
- `src/features/projects/project-form.tsx`: Client Component com `useActionState`, labels por campo, `<fieldset>/<legend>` para ambiente e resumo de erro com `role="alert"`.
- `src/features/projects/actions.ts`: Server Action que valida no servidor e redireciona para `/projects?created=1`.
- `src/features/projects/project-list.tsx`: componente de apresentação da listagem.
- `src/lib/projects.ts`: cliente HTTP e tipos do contrato `/api/v1/projects`.
- `src/lib/projects-validation.ts`: leitura e validação imediata do formulário; a API continua sendo a fonte autoritativa das regras.

A base da API vem de `NEXT_PUBLIC_API_BASE_URL`, com fallback para `http://localhost:8000` no desenvolvimento no host. No Compose, o valor é `http://api:8000` porque o `fetch` acontece no servidor do Next.

## Comandos

Executados a partir da raiz do monorepo:

```powershell
pnpm lint
pnpm format:check
pnpm typecheck
pnpm test
pnpm --filter @a11ypulse/web build
pnpm test:e2e
```

Antes dos testes E2E: `pnpm exec playwright install chromium` e `docker compose up -d --build --wait` (os cenários de `projects.spec.ts` usam a API real). Se já houver servidor em `localhost:3000`, o Playwright o reutiliza.

## Testes

- Vitest/Testing Library cobrem componentes de apresentação e a validação pura do formulário.
- Páginas assíncronas são cobertas por Playwright: o Vitest não suporta Server Components assíncronos.
- O smoke test de teclado da home continua em `e2e/home.spec.ts`.

## Convenções

- Rotas em `src/app`, componentes reutilizáveis em `src/components`, funcionalidades em `src/features` e utilitários em `src/lib`.
- HTML semântico, `lang="pt-BR"`, link de salto para o conteúdo principal e foco visível desde a base.
- Sem biblioteca visual pesada: Tailwind e elementos nativos.
- Prettier e ESLint compartilham a mesma responsabilidade de estilo: o ESLint verifica código, o Prettier formata; não há regras de formatação duplicadas.

Mais detalhes em [`../../docs/development/README.md`](../../docs/development/README.md).
