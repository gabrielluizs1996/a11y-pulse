import { describe, expect, it } from "vitest";

import {
  initialProjectFormValues,
  parseProjectForm,
  toCreateProjectPayload,
  validateMonitoredUrl,
  validateProjectForm,
} from "./projects-validation";

function formData(values: Record<string, string>): FormData {
  const data = new FormData();
  for (const [key, value] of Object.entries(values)) {
    data.set(key, value);
  }
  return data;
}

describe("parseProjectForm", () => {
  it("lê campos e ignora valores que não são texto", () => {
    const data = formData({
      name: " Site ",
      environment: "staging",
    });
    data.append("name", "ignorado");

    const values = parseProjectForm(data);

    expect(values.name).toBe(" Site ");
    expect(values.description).toBe("");
    expect(values.environment).toBe("staging");
  });
});

describe("validateMonitoredUrl", () => {
  it.each([
    ["http://localhost/admin", "Host da URL monitorada não é permitido."],
    ["http://192.168.1.10", "Host da URL monitorada não é permitido."],
    ["http://127.0.0.1", "Host da URL monitorada não é permitido."],
    ["ftp://example.com", "A URL deve usar http ou https."],
    ["http://user:pass@example.com", "A URL não pode conter credenciais."],
    ["example.com", "URL inválida. Informe uma URL completa."],
    ["", "Informe a URL monitorada."],
  ])("rejeita %s", (url, message) => {
    expect(validateMonitoredUrl(url)).toBe(message);
  });

  it("aceita URL pública", () => {
    expect(validateMonitoredUrl("HTTP://Example.com")).toBeNull();
  });
});

describe("validateProjectForm", () => {
  it("exige nome do projeto", () => {
    const errors = validateProjectForm({
      ...initialProjectFormValues,
      name: "   ",
    });

    expect(errors.name).toBe("Informe o nome do projeto.");
  });

  it("exige ambiente conhecido", () => {
    const errors = validateProjectForm({
      ...initialProjectFormValues,
      name: "Site",
      environment: "producao",
    });

    expect(errors.environment).toBe("Escolha um ambiente válido.");
  });

  it("exige aplicação e URL quando um dos campos é preenchido", () => {
    const errors = validateProjectForm({
      ...initialProjectFormValues,
      name: "Site",
      applicationName: "Público",
    });

    expect(errors.url).toBe("Informe a URL monitorada.");
  });

  it("não exige aplicação quando o projeto é criado vazio", () => {
    const errors = validateProjectForm({
      ...initialProjectFormValues,
      name: "Site",
    });

    expect(errors).toEqual({});
  });

  it("não registra erro quando aplicação e URL são válidas", () => {
    const errors = validateProjectForm({
      ...initialProjectFormValues,
      name: "Site",
      applicationName: "Público",
      url: "https://example.com/",
    });

    expect(Object.keys(errors)).toHaveLength(0);
  });
});

describe("toCreateProjectPayload", () => {
  it("normaliza texto e omite aplicação vazia", () => {
    const payload = toCreateProjectPayload({
      ...initialProjectFormValues,
      name: "  Site  ",
      description: "  ",
    });

    expect(payload).toEqual({
      name: "Site",
      description: null,
      applications: [],
    });
  });

  it("envia aplicação e URL quando preenchidas", () => {
    const payload = toCreateProjectPayload({
      name: "Site",
      description: "Monitoramento",
      applicationName: " Público ",
      url: " HTTP://Example.com ",
      environment: "staging",
    });

    expect(payload.applications).toEqual([
      {
        name: "Público",
        monitored_urls: [{ url: "HTTP://Example.com", environment: "staging" }],
      },
    ]);
  });
});
