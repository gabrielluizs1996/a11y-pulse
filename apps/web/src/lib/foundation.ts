import type { StatusItem } from "@/components/status-list";

export const foundationItems: readonly StatusItem[] = [
  { label: "API FastAPI e health check", status: "configurado" },
  { label: "PostgreSQL e Redis via Docker Compose", status: "configurado" },
  { label: "Lint, tipos e testes automatizados", status: "configurado" },
  { label: "Auditorias de acessibilidade", status: "planejado" },
];
