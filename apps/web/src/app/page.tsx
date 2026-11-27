import Link from "next/link";

import { FoundationOverview } from "@/features/foundation/foundation-overview";

export default function Home() {
  return (
    <main id="conteudo" className="mx-auto w-full max-w-3xl flex-1 px-6 py-16">
      <p className="text-sm font-medium uppercase tracking-wide text-blue-700 dark:text-blue-400">
        Observabilidade contínua de acessibilidade
      </p>
      <h1 className="mt-3 text-4xl font-semibold tracking-tight">A11yPulse</h1>
      <p className="mt-4 text-lg text-zinc-600 dark:text-zinc-400">
        Página técnica de validação do frontend. O produto acompanhará a saúde
        da acessibilidade digital ao longo do tempo.
      </p>
      <p className="mt-8">
        <Link
          href="/projects"
          className="text-blue-700 underline dark:text-blue-400"
        >
          Ver projetos
        </Link>
      </p>
      <FoundationOverview />
    </main>
  );
}
