import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SkipLink } from "./skip-link";

describe("SkipLink", () => {
  it("aponta para o conteúdo principal", () => {
    render(<SkipLink />);

    expect(
      screen.getByRole("link", { name: "Ir para o conteúdo principal" }),
    ).toHaveAttribute("href", "#conteudo");
  });
});
