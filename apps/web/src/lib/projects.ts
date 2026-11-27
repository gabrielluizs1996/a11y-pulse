export const PROJECTS_ENDPOINT = "/api/v1/projects";

export type UrlEnvironment = "production" | "staging" | "development";

export interface MonitoredUrl {
  id: string;
  url: string;
  environment: UrlEnvironment;
  active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Application {
  id: string;
  project_id: string;
  name: string;
  active: boolean;
  created_at: string;
  updated_at: string;
  monitored_urls: MonitoredUrl[];
}

export interface Project {
  id: string;
  name: string;
  description: string | null;
  active: boolean;
  created_at: string;
  updated_at: string;
  applications: Application[];
}

export interface CreateProjectPayload {
  name: string;
  description: string | null;
  applications: Array<{
    name: string;
    monitored_urls: Array<{ url: string; environment: UrlEnvironment }>;
  }>;
}

function apiBaseUrl(): string {
  return (
    process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
  ).replace(/\/$/, "");
}

async function errorMessage(
  response: Response,
  fallback: string,
): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string" && body.detail.length > 0) {
      return body.detail;
    }
  } catch {
    // O corpo não é JSON; mantemos a mensagem genérica.
  }
  return fallback;
}

export async function listProjects(): Promise<Project[]> {
  const response = await fetch(`${apiBaseUrl()}${PROJECTS_ENDPOINT}`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(
      await errorMessage(response, "Não foi possível carregar os projetos."),
    );
  }
  return (await response.json()) as Project[];
}

export async function createProject(
  payload: CreateProjectPayload,
): Promise<Project> {
  const response = await fetch(`${apiBaseUrl()}${PROJECTS_ENDPOINT}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(
      await errorMessage(response, "Não foi possível criar o projeto."),
    );
  }
  return (await response.json()) as Project;
}
