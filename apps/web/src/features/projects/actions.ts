"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { createProject } from "@/lib/projects";
import {
  parseProjectForm,
  toCreateProjectPayload,
  validateProjectForm,
  type ProjectFormState,
} from "@/lib/projects-validation";

export async function createProjectAction(
  _previousState: ProjectFormState,
  formData: FormData,
): Promise<ProjectFormState> {
  const values = parseProjectForm(formData);
  const errors = validateProjectForm(values);
  if (Object.keys(errors).length > 0) {
    return {
      status: "error",
      message: "Revise os campos destacados antes de continuar.",
      errors,
      values,
    };
  }

  try {
    await createProject(toCreateProjectPayload(values));
  } catch (error) {
    return {
      status: "error",
      message:
        error instanceof Error
          ? error.message
          : "Não foi possível criar o projeto.",
      errors: {},
      values,
    };
  }

  revalidatePath("/projects");
  redirect("/projects?created=1");
}
