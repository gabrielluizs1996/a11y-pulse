import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import Home from "./page";

describe("página inicial", () => {
  it("renderiza o título e a seção da fundação", () => {
    render(<Home />);

    expect(
      screen.getByRole("heading", { level: 1, name: "A11yPulse" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Fundação técnica" }),
    ).toBeInTheDocument();
  });
});
