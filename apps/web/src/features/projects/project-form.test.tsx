import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import {
  initialProjectFormState,
  type ProjectFormState,
} from "@/lib/projects-validation";
import { ProjectForm } from "./project-form";

describe("ProjectForm", () => {
  it("renderiza campos rotulados, grupos e botão de envio", () => {
    const action = vi.fn(
      async (): Promise<ProjectFormState> => initialProjectFormState,
    );

    render(<ProjectForm action={action} />);

    expect(screen.getByLabelText("Nome do projeto")).toBeInTheDocument();
    expect(screen.getByLabelText("Descrição (opcional)")).toBeInTheDocument();
    expect(screen.getByLabelText("Nome da aplicação")).toBeInTheDocument();
    expect(screen.getByLabelText("URL monitorada")).toBeInTheDocument();
    expect(
      screen.getByRole("group", {
        name: "Aplicação e URL monitorada (opcional)",
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Ambiente" })).toBeInTheDocument();
    expect(screen.getAllByRole("radio")).toHaveLength(3);
    expect(screen.getByRole("radio", { name: "production" })).toBeChecked();
    expect(screen.getByRole("button", { name: "Criar projeto" })).toBeEnabled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("mostra resumo de erro e preserva os valores informados", async () => {
    const action = vi.fn(
      async (
        _state: ProjectFormState,
        data: FormData,
      ): Promise<ProjectFormState> => ({
        status: "error",
        message: "Revise os campos destacados antes de continuar.",
        errors: { url: "Host da URL monitorada não é permitido." },
        values: {
          ...initialProjectFormState.values,
          name: String(data.get("name") ?? ""),
        },
      }),
    );

    render(<ProjectForm action={action} />);
    fireEvent.change(screen.getByLabelText("Nome do projeto"), {
      target: { value: "Site" },
    });
    fireEvent.submit(
      screen.getByRole("button", { name: "Criar projeto" }).closest("form")!,
    );

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Host da URL monitorada não é permitido.",
      );
    });
    expect(action).toHaveBeenCalled();
    expect(screen.getByLabelText("Nome do projeto")).toHaveValue("Site");
    expect(screen.getByLabelText("Nome do projeto")).toHaveAttribute(
      "aria-invalid",
      "false",
    );
    expect(screen.getByLabelText("URL monitorada")).toHaveAttribute(
      "aria-invalid",
      "true",
    );
  });
});
