import Link from "next/link";

import { createProjectAction } from "@/features/projects/actions";
import { ProjectForm } from "@/features/projects/project-form";

export default function NewProjectPage() {
  return (
    <main id="conteudo" className="mx-auto w-full max-w-4xl flex-1 px-6 py-16">
      <p className="text-sm font-medium uppercase tracking-wide text-blue-700 dark:text-blue-400">
        Projects
      </p>
      <h1 className="mt-3 text-4xl font-semibold tracking-tight">
        Novo projeto
      </h1>
      <p className="mt-4 text-zinc-600 dark:text-zinc-400">
        O cadastro define o escopo do monitoramento. A validação é aplicada no
        servidor antes de salvar.
      </p>
      <ProjectForm action={createProjectAction} />
      <p className="mt-8 text-sm">
        <Link
          href="/projects"
          className="text-blue-700 underline dark:text-blue-400"
        >
          Voltar para projetos
        </Link>
      </p>
    </main>
  );
}
