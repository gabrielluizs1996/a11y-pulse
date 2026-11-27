export type StatusItem = {
  label: string;
  status: "configurado" | "planejado";
};

export function StatusList({ items }: { items: readonly StatusItem[] }) {
  return (
    <dl className="grid gap-3 sm:grid-cols-2">
      {items.map((item) => (
        <div
          key={item.label}
          className="rounded-lg border border-zinc-200 p-4 dark:border-zinc-800"
        >
          <dt className="font-medium">{item.label}</dt>
          <dd className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
            {item.status}
          </dd>
        </div>
      ))}
    </dl>
  );
}
