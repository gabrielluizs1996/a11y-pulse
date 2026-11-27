import { StatusList } from "@/components/status-list";
import { foundationItems } from "@/lib/foundation";

export function FoundationOverview() {
  return (
    <section aria-labelledby="fundacao-titulo" className="mt-12">
      <h2 id="fundacao-titulo" className="text-xl font-semibold">
        Fundação técnica
      </h2>
      <p className="mt-2 text-zinc-600 dark:text-zinc-400">
        Esta entrega prepara apenas a base do produto. As funcionalidades de
        auditoria ainda não estão implementadas.
      </p>
      <div className="mt-6">
        <StatusList items={foundationItems} />
      </div>
    </section>
  );
}
