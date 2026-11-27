import { Suspense } from "react";
import Link from "next/link";

import { ProjectList } from "@/features/projects/project-list";
import { listProjects } from "@/lib/projects";

type ProjectsSearchParams = Promise<{
  [key: string]: string | string[] | undefined;
}>;

async function ProjectsContent({
  searchParams,
}: {
  searchParams: ProjectsSearchParams;
}) {
  const [{ created }, projects] = await Promise.all([
    searchParams,
    listProjects(),
  ]);

  return (
    <>
      {created === "1" && (
        <p
          role="status"
          className="mt-6 rounded-md border border-green-300 bg-green-50 p-3 text-sm text-green-900 dark:border-green-900 dark:bg-green-950 dark:text-green-100"
        >
          Projeto criado com sucesso.
        </p>
      )}
      <ProjectList projects={projects} />
    </>
  );
}

export default function ProjectsPage({
  searchParams,
}: {
  searchParams: ProjectsSearchParams;
}) {
  return (
    <main id="conteudo" className="mx-auto w-full max-w-4xl flex-1 px-6 py-16">
      <p className="text-sm font-medium uppercase tracking-wide text-blue-700 dark:text-blue-400">
        Projects
      </p>
      <h1 className="mt-3 text-4xl font-semibold tracking-tight">Projetos</h1>
      <p className="mt-4 text-zinc-600 dark:text-zinc-400">
        Defina quais aplicações e URLs serão monitoradas. Nenhuma auditoria é
        executada nesta etapa.
      </p>
      <Link
        href="/projects/new"
        className="mt-6 inline-block rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white dark:bg-blue-600"
      >
        Novo projeto
      </Link>
      <Suspense
        fallback={<p className="mt-6 text-zinc-500">Carregando projetos…</p>}
      >
        <ProjectsContent searchParams={searchParams} />
      </Suspense>
    </main>
  );
}
