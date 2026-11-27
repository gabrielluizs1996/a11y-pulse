import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Project } from "@/lib/projects";
import { ProjectList } from "./project-list";

function project(overrides: Partial<Project> = {}): Project {
  return {
    id: "11111111-1111-4111-8111-111111111111",
    name: "Site institucional",
    description: "Página pública",
    active: true,
    created_at: "2026-11-26T00:00:00Z",
    updated_at: "2026-11-26T00:00:00Z",
    applications: [],
    ...overrides,
  };
}

describe("ProjectList", () => {
  it("explica o estado vazio", () => {
    render(<ProjectList projects={[]} />);

    expect(screen.getByText(/Nenhum projeto cadastrado/)).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("renderiza tabela com cabeçalhos e dados semânticos", () => {
    const projects = [
      project({
        applications: [
          {
            id: "22222222-2222-4222-8222-222222222222",
            project_id: "11111111-1111-4111-8111-111111111111",
            name: "Público",
            active: true,
            created_at: "2026-11-26T00:00:00Z",
            updated_at: "2026-11-26T00:00:00Z",
            monitored_urls: [],
          },
        ],
      }),
      project({
        id: "33333333-3333-4333-8333-333333333333",
        name: "Intranet",
        description: null,
        active: false,
      }),
    ];

    render(<ProjectList projects={projects} />);

    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(
      screen.getByRole("columnheader", { name: "Projeto" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Página pública")).toBeInTheDocument();
    expect(
      screen.getByRole("rowheader", { name: "Site institucional" }),
    ).toBeInTheDocument();
    expect(screen.getByText("1")).toBeInTheDocument();
    expect(screen.getByText("Ativo")).toBeInTheDocument();
    expect(screen.getByText("Inativo")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
  });
});
