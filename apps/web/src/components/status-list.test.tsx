import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StatusList } from "./status-list";

describe("StatusList", () => {
  it("apresenta rótulos e estados em texto", () => {
    render(<StatusList items={[{ label: "API", status: "configurado" }]} />);

    expect(screen.getByText("API")).toBeInTheDocument();
    expect(screen.getByText("configurado")).toBeInTheDocument();
  });
});
