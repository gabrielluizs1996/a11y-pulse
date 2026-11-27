import type { Project } from "@/lib/projects";

export function ProjectList({ projects }: { projects: readonly Project[] }) {
  if (projects.length === 0) {
    return (
      <p className="mt-6 rounded-lg border border-dashed border-zinc-300 p-6 text-zinc-600 dark:border-zinc-700 dark:text-zinc-400">
        Nenhum projeto cadastrado. Crie o primeiro projeto para definir o que
        será monitorado.
      </p>
    );
  }

  return (
    <div className="mt-6 overflow-x-auto">
      <table className="w-full border-collapse text-left text-sm">
        <caption className="pb-3 text-left font-medium">
          Projetos cadastrados
        </caption>
        <thead>
          <tr className="border-b border-zinc-200 dark:border-zinc-800">
            <th scope="col" className="py-3 pr-4">
              Projeto
            </th>
            <th scope="col" className="py-3 pr-4">
              Descrição
            </th>
            <th scope="col" className="py-3 pr-4">
              Aplicações
            </th>
            <th scope="col" className="py-3">
              Status
            </th>
          </tr>
        </thead>
        <tbody>
          {projects.map((project) => (
            <tr
              key={project.id}
              className="border-b border-zinc-100 dark:border-zinc-900"
            >
              <th scope="row" className="py-3 pr-4 font-medium">
                {project.name}
              </th>
              <td className="py-3 pr-4 text-zinc-600 dark:text-zinc-400">
                {project.description ?? "—"}
              </td>
              <td className="py-3 pr-4">{project.applications.length}</td>
              <td className="py-3">{project.active ? "Ativo" : "Inativo"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
