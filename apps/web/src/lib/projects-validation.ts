import type { CreateProjectPayload, UrlEnvironment } from "./projects";

export const URL_ENVIRONMENTS: readonly UrlEnvironment[] = [
  "production",
  "staging",
  "development",
];

const NAME_MAX = 200;
const DESCRIPTION_MAX = 2000;
const URL_MAX = 2000;
const BLOCKED_HOSTNAMES = new Set(["localhost", "localhost.localdomain"]);
const BLOCKED_SUFFIXES = [".localhost", ".local", ".internal"];

export interface ProjectFormValues {
  name: string;
  description: string;
  applicationName: string;
  url: string;
  environment: string;
}

export interface ProjectFormErrors {
  name?: string;
  description?: string;
  applicationName?: string;
  url?: string;
  environment?: string;
}

export interface ProjectFormState {
  status: "idle" | "error";
  message: string | null;
  errors: ProjectFormErrors;
  values: ProjectFormValues;
}

export const initialProjectFormValues: ProjectFormValues = {
  name: "",
  description: "",
  applicationName: "",
  url: "",
  environment: "production",
};

export const initialProjectFormState: ProjectFormState = {
  status: "idle",
  message: null,
  errors: {},
  values: initialProjectFormValues,
};

function field(formData: FormData, name: string): string {
  const value = formData.get(name);
  return typeof value === "string" ? value : "";
}

export function parseProjectForm(formData: FormData): ProjectFormValues {
  return {
    name: field(formData, "name"),
    description: field(formData, "description"),
    applicationName: field(formData, "applicationName"),
    url: field(formData, "url"),
    environment: field(formData, "environment"),
  };
}

function isBlockedIp(host: string): boolean {
  const octets = host.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/);
  if (octets) {
    const [a, b] = octets.slice(1).map(Number);
    if (octets.slice(1).some((part) => Number(part) > 255)) {
      return false;
    }
    return (
      a === 0 ||
      a === 10 ||
      a === 127 ||
      a >= 224 ||
      (a === 169 && b === 254) ||
      (a === 172 && b >= 16 && b <= 31) ||
      (a === 192 && b === 168) ||
      (a === 100 && b >= 64 && b <= 127)
    );
  }

  if (!host.includes(":")) {
    return false;
  }
  const ipv6 = host.replace(/^\[/, "").replace(/\]$/, "").toLowerCase();
  return (
    ipv6 === "::" ||
    ipv6 === "::1" ||
    ipv6.startsWith("fe80:") ||
    ipv6.startsWith("fc") ||
    ipv6.startsWith("fd") ||
    ipv6.startsWith("ff") ||
    ipv6.startsWith("::ffff:127.")
  );
}

/**
 * Feedback imediato no navegador. A API revalida tudo e continua sendo a
 * fonte autoritativa das regras de domínio.
 */
export function validateMonitoredUrl(raw: string): string | null {
  const value = raw.trim();
  if (!value) {
    return "Informe a URL monitorada.";
  }
  if (value.includes("\\")) {
    return "A URL não pode conter barra invertida.";
  }
  if (value.length > URL_MAX) {
    return `A URL deve ter no máximo ${URL_MAX} caracteres.`;
  }

  let parsed: URL;
  try {
    parsed = new URL(value);
  } catch {
    return "URL inválida. Informe uma URL completa.";
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    return "A URL deve usar http ou https.";
  }
  if (parsed.username || parsed.password) {
    return "A URL não pode conter credenciais.";
  }

  const host = parsed.hostname.toLowerCase().replace(/\.$/, "");
  if (!host) {
    return "A URL não possui host.";
  }
  if (
    BLOCKED_HOSTNAMES.has(host) ||
    BLOCKED_SUFFIXES.some((suffix) => host.endsWith(suffix)) ||
    isBlockedIp(host)
  ) {
    return "Host da URL monitorada não é permitido.";
  }
  return null;
}

export function validateProjectForm(
  values: ProjectFormValues,
): ProjectFormErrors {
  const errors: ProjectFormErrors = {};
  const name = values.name.trim();
  if (!name) {
    errors.name = "Informe o nome do projeto.";
  } else if (name.length > NAME_MAX) {
    errors.name = `O nome deve ter no máximo ${NAME_MAX} caracteres.`;
  }

  if (values.description.trim().length > DESCRIPTION_MAX) {
    errors.description = `A descrição deve ter no máximo ${DESCRIPTION_MAX} caracteres.`;
  }

  if (!URL_ENVIRONMENTS.includes(values.environment as UrlEnvironment)) {
    errors.environment = "Escolha um ambiente válido.";
  }

  const hasApplication =
    values.applicationName.trim().length > 0 || values.url.trim().length > 0;
  if (hasApplication) {
    const applicationName = values.applicationName.trim();
    if (!applicationName) {
      errors.applicationName = "Informe o nome da aplicação.";
    } else if (applicationName.length > NAME_MAX) {
      errors.applicationName = `O nome deve ter no máximo ${NAME_MAX} caracteres.`;
    }
    const urlError = validateMonitoredUrl(values.url);
    if (urlError) {
      errors.url = urlError;
    }
  }

  return errors;
}

export function toCreateProjectPayload(
  values: ProjectFormValues,
): CreateProjectPayload {
  const applications: CreateProjectPayload["applications"] = [];
  if (values.applicationName.trim() || values.url.trim()) {
    applications.push({
      name: values.applicationName.trim(),
      monitored_urls: [
        {
          url: values.url.trim(),
          environment: values.environment as UrlEnvironment,
        },
      ],
    });
  }

  return {
    name: values.name.trim(),
    description: values.description.trim() || null,
    applications,
  };
}
