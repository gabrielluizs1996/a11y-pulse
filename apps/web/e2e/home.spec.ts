import { expect, test } from "@playwright/test";

test("a página inicial descreve a fundação", async ({ page }) => {
  await page.goto("/");

  await expect(
    page.getByRole("heading", { level: 1, name: "A11yPulse" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Fundação técnica" }),
  ).toBeVisible();
});

test("o link de salto recebe foco via teclado", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");

  await expect(
    page.getByRole("link", { name: "Ir para o conteúdo principal" }),
  ).toBeFocused();
});
