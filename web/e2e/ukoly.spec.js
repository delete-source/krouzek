import { expect } from "@playwright/test";
import { content, post, registerStudent, test } from "./helpers.js";

// Dva úkoly z první odemčené sekce, které jdou ověřit bez vstupů.
const [taskA, taskB] = content.topics
  .find((t) => t.default_unlocked)
  .tasks.filter((x) => x.check?.cases?.every((c) => !c.in.length));

const taskRow = (page, task) =>
  page.getByRole("listitem").filter({ has: page.getByRole("heading", { name: task.title, exact: true }) });
const editor = (page) => page.getByLabel("Kód v Pythonu");

async function openTask(page, task) {
  await taskRow(page, task).getByRole("button", { name: "Otevřít v Playgroundu" }).click();
  await expect(page.getByRole("region", { name: "Playground" }).getByText(`Úkol: ${task.title}`)).toBeVisible();
}

async function studentWithTasks(newPerson, nick) {
  const page = await registerStudent(newPerson, nick);
  await page.goto(`/#${content.topics.find((t) => t.default_unlocked).id}`);
  return page;
}

const savedCode = async (page) => (await (await page.request.get("/api/progress")).json()).code;
const isSave = (r) => r.url().endsWith("/api/progress") && r.request().method() === "POST";

test("splněný úkol i kód přežijí obnovení stránky", async ({ newPerson }) => {
  const page = await studentWithTasks(newPerson, "Pilná");
  await openTask(page, taskA);
  const codeSaved = page.waitForResponse((r) => isSave(r) && r.request().postDataJSON().code === taskA.solution);
  await editor(page).fill(taskA.solution);
  await page.getByRole("button", { name: "Spustit" }).click();
  await expect(page.locator("#out")).toContainText("Hotovo");

  const doneSaved = page.waitForResponse((r) => isSave(r) && r.request().postDataJSON().done);
  await page.getByRole("button", { name: "Ověřit" }).click();
  await expect(page.locator("#out")).toContainText("Úkol splněn");
  await Promise.all([codeSaved, doneSaved]);

  await page.reload();
  await expect(taskRow(page, taskA).getByRole("img", { name: "Splněno" })).toBeVisible();
  await openTask(page, taskA);
  await expect(editor(page)).toHaveValue(taskA.solution);
});

test("výpadek při načítání postupu nepřepíše uložený kód", async ({ newPerson }) => {
  const page = await studentWithTasks(newPerson, "Výpadek");
  const code = 'print("uloženo minule")';
  expect((await post(page, "/api/progress", { task: taskA.id, code })).ok()).toBe(true);

  await page.route("**/api/progress", (route) => route.fulfill({ status: 503, json: {} }), { times: 1 });
  const failed = page.waitForResponse((r) => r.url().endsWith("/api/progress") && r.status() === 503);
  await page.reload();
  await failed;

  await openTask(page, taskA);
  await expect(editor(page)).toHaveValue(code);
  expect((await savedCode(page))[taskA.id]).toBe(code);
});

test("rychlé přepnutí mezi úkoly uloží kód obou", async ({ newPerson }) => {
  const page = await studentWithTasks(newPerson, "Rychlík");
  await openTask(page, taskA);
  await editor(page).fill("a = 1");
  await editor(page).press("Escape");
  await openTask(page, taskB);
  await editor(page).fill("b = 2");
  await expect.poll(() => savedCode(page)).toEqual({ [taskA.id]: "a = 1", [taskB.id]: "b = 2" });
});

test("kód se po výpadku ukládání uloží sám", async ({ newPerson }) => {
  const page = await studentWithTasks(newPerson, "Trpělivá");
  await page.route("**/api/progress", (route) => route.fulfill({ status: 503, json: {} }));
  await openTask(page, taskA);
  const failed = page.waitForResponse((r) => isSave(r) && r.status() === 503);
  await editor(page).fill("x = 1");
  await failed;
  await page.unroute("**/api/progress");
  await expect.poll(() => savedCode(page), { timeout: 15_000 }).toEqual({ [taskA.id]: "x = 1" });
});
