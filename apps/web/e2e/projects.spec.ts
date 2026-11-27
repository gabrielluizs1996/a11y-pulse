import { randomUUID } from "node:crypto";

import { expect, test } from "@playwright/test";

test("cria um projeto e o encontra na listagem", async ({ page }) => {
  const name = `Projeto ${randomUUID().slice(0, 8)}`;

  await page.goto("/projects");
  await page.getByRole("link", { name: "Novo projeto" }).click();
  await expect(page).toHaveURL(/\/projects\/new$/);

  await page.getByLabel("Nome do projeto").fill(name);
  await page.getByLabel("Descrição (opcional)").fill("Criado por E2E");
  await page.getByLabel("Nome da aplicação").fill("Público");
  await page.getByLabel("URL monitorada").fill("https://example.com/");
  await page.getByRole("radio", { name: "staging" }).check();
  await page.getByRole("button", { name: "Criar projeto" }).click();

  await expect(page).toHaveURL(/\/projects\?created=1$/);
  await expect(page.getByRole("status")).toHaveText(
    "Projeto criado com sucesso.",
  );
  const row = page
    .getByRole("row")
    .filter({ has: page.getByRole("rowheader", { name }) });
  await expect(row).toContainText("Criado por E2E");
  await expect(row).toContainText("Ativo");
});

test("mostra erro de validação sem descartar os valores", async ({ page }) => {
  await page.goto("/projects/new");

  await page.getByLabel("Nome do projeto").fill("Projeto inválido");
  await page.getByLabel("Nome da aplicação").fill("Público");
  await page.getByLabel("URL monitorada").fill("http://localhost");
  await page.getByRole("button", { name: "Criar projeto" }).click();

  await expect(page.locator("form").getByRole("alert")).toContainText(
    "Host da URL monitorada não é permitido.",
  );
  await expect(page.getByLabel("Nome do projeto")).toHaveValue(
    "Projeto inválido",
  );
});

test("o link de salto funciona na listagem", async ({ page }) => {
  await page.goto("/projects");
  await page.keyboard.press("Tab");

  await expect(
    page.getByRole("link", { name: "Ir para o conteúdo principal" }),
  ).toBeFocused();
});
