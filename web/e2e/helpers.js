import { readFileSync } from "node:fs";
import { expect, test as base } from "@playwright/test";

export const PORT = 8821; // jiný než vývojový server (8765) a Vite (5173)
export const BASE_URL = `http://127.0.0.1:${PORT}`;
// Platí jen pro dočasný server z e2e/server.py.
export const PASSWORD = "e2e-heslo-ucitele";
export const CLASS_CODE = "e2e-kod-tridy";
const PIN = "4821";

export const content = JSON.parse(readFileSync(new URL("../../server/content.json", import.meta.url), "utf8"));

// newPerson() otevře stránku ve vlastním kontextu: každý žák i učitel má svoje cookies jako na vlastním PC.
export const test = base.extend({
  newPerson: async ({ browser }, use) => {
    const contexts = [];
    const blocked = [];
    await use(async () => {
      const context = await browser.newContext();
      contexts.push(context);
      context.on("console", (m) => m.text().includes("Content Security Policy") && blocked.push(m.text()));
      return context.newPage();
    });
    for (const context of contexts) await context.close();
    expect(blocked, "Content-Security-Policy z nginx něco zablokovala").toEqual([]);
  },
});

export async function registerStudent(newPerson, nick) {
  const page = await newPerson();
  await page.goto("/");
  await page.getByRole("tab", { name: "Nový účet" }).click();
  await page.getByLabel("Přezdívka").fill(nick);
  await page.getByLabel("Kód třídy").fill(CLASS_CODE);
  await page.getByLabel("PIN", { exact: true }).fill(PIN);
  await page.getByRole("button", { name: "Založit účet" }).click();
  await page.getByRole("button", { name: `Účet: ${nick}` }).waitFor();
  return page;
}

export async function loginTeacher(newPerson) {
  const page = await newPerson();
  await page.goto("/");
  await page.getByRole("button", { name: "Jsem učitel" }).click();
  const dialog = page.getByRole("dialog", { name: "Přihlášení učitele" });
  await dialog.getByLabel("Heslo učitele").fill(PASSWORD);
  await dialog.getByRole("button", { name: "Přihlásit" }).click();
  await page.getByText("Režim učitele").waitFor();
  return page;
}

// POST pod přihlášením dané stránky. Server ho pouští jen se známým Origin.
export const post = (page, url, data) => page.request.post(url, { data, headers: { origin: BASE_URL } });
