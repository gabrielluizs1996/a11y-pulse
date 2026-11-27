"use client";

import { useActionState } from "react";

import {
  initialProjectFormState,
  URL_ENVIRONMENTS,
  type ProjectFormState,
} from "@/lib/projects-validation";

export type ProjectFormAction = (
  state: ProjectFormState,
  formData: FormData,
) => Promise<ProjectFormState>;

const fieldClass =
  "mt-1 w-full rounded-md border border-zinc-300 px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900";

export function ProjectForm({ action }: { action: ProjectFormAction }) {
  const [state, formAction, pending] = useActionState(
    action,
    initialProjectFormState,
  );
  const errorMessages = Object.values(state.errors).filter(
    (message): message is string => Boolean(message),
  );

  return (
    <form action={formAction} className="mt-8 max-w-2xl space-y-6">
      {state.status === "error" && (
        <div
          role="alert"
          className="rounded-md border border-red-300 bg-red-50 p-4 text-sm text-red-900 dark:border-red-900 dark:bg-red-950 dark:text-red-100"
        >
          <p className="font-medium">{state.message}</p>
          {errorMessages.length > 0 && (
            <ul className="mt-2 list-disc pl-5">
              {errorMessages.map((message) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div>
        <label htmlFor="project-name" className="block text-sm font-medium">
          Nome do projeto
        </label>
        <input
          id="project-name"
          name="name"
          type="text"
          required
          maxLength={200}
          autoComplete="off"
          defaultValue={state.values.name}
          aria-invalid={Boolean(state.errors.name)}
          aria-describedby={
            state.errors.name ? "project-name-error" : undefined
          }
          className={fieldClass}
        />
        {state.errors.name && (
          <p
            id="project-name-error"
            className="mt-1 text-sm text-red-700 dark:text-red-300"
          >
            {state.errors.name}
          </p>
        )}
      </div>

      <div>
        <label
          htmlFor="project-description"
          className="block text-sm font-medium"
        >
          Descrição (opcional)
        </label>
        <textarea
          id="project-description"
          name="description"
          rows={3}
          maxLength={2000}
          defaultValue={state.values.description}
          aria-invalid={Boolean(state.errors.description)}
          aria-describedby={
            state.errors.description ? "project-description-error" : undefined
          }
          className={fieldClass}
        />
        {state.errors.description && (
          <p
            id="project-description-error"
            className="mt-1 text-sm text-red-700 dark:text-red-300"
          >
            {state.errors.description}
          </p>
        )}
      </div>

      <fieldset className="space-y-4 rounded-lg border border-zinc-200 p-4 dark:border-zinc-800">
        <legend className="px-1 text-sm font-medium">
          Aplicação e URL monitorada (opcional)
        </legend>
        <p className="text-sm text-zinc-600 dark:text-zinc-400">
          Preencha os dois campos para monitorar uma URL. A aplicação pode ser
          adicionada depois.
        </p>

        <div>
          <label
            htmlFor="application-name"
            className="block text-sm font-medium"
          >
            Nome da aplicação
          </label>
          <input
            id="application-name"
            name="applicationName"
            type="text"
            maxLength={200}
            defaultValue={state.values.applicationName}
            aria-invalid={Boolean(state.errors.applicationName)}
            aria-describedby={
              state.errors.applicationName
                ? "application-name-error"
                : undefined
            }
            className={fieldClass}
          />
          {state.errors.applicationName && (
            <p
              id="application-name-error"
              className="mt-1 text-sm text-red-700 dark:text-red-300"
            >
              {state.errors.applicationName}
            </p>
          )}
        </div>

        <div>
          <label htmlFor="monitored-url" className="block text-sm font-medium">
            URL monitorada
          </label>
          <input
            id="monitored-url"
            name="url"
            type="url"
            inputMode="url"
            maxLength={2000}
            placeholder="https://exemplo.com/"
            defaultValue={state.values.url}
            aria-invalid={Boolean(state.errors.url)}
            aria-describedby={
              state.errors.url ? "monitored-url-error" : undefined
            }
            className={fieldClass}
          />
          {state.errors.url && (
            <p
              id="monitored-url-error"
              className="mt-1 text-sm text-red-700 dark:text-red-300"
            >
              {state.errors.url}
            </p>
          )}
        </div>

        <fieldset>
          <legend className="text-sm font-medium">Ambiente</legend>
          <div className="mt-2 flex flex-wrap gap-4">
            {URL_ENVIRONMENTS.map((environment) => (
              <label
                key={environment}
                className="flex items-center gap-2 text-sm"
              >
                <input
                  type="radio"
                  name="environment"
                  value={environment}
                  defaultChecked={state.values.environment === environment}
                />
                {environment}
              </label>
            ))}
          </div>
          {state.errors.environment && (
            <p className="mt-1 text-sm text-red-700 dark:text-red-300">
              {state.errors.environment}
            </p>
          )}
        </fieldset>
      </fieldset>

      <button
        type="submit"
        disabled={pending}
        className="rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white disabled:cursor-wait disabled:opacity-70 dark:bg-blue-600"
      >
        {pending ? "Salvando…" : "Criar projeto"}
      </button>
    </form>
  );
}
