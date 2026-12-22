import { expect } from "@playwright/test";
import { content, loginTeacher, registerStudent, test } from "./helpers.js";

const topic = content.topics.find((t) => t.quizzes);
const quiz = topic.quizzes[0];
const total = quiz.questions.length;

const wrong = (q) => (q.answer + 1) % q.options.length;
const players = [
  { nick: "Jistota", choose: (q) => q.answer },
  { nick: "Napůl", choose: (q, i) => (i % 2 ? wrong(q) : q.answer) },
  { nick: "Smolař", choose: wrong },
];

const quizRow = (page) =>
  page.getByRole("listitem").filter({ has: page.getByRole("heading", { name: quiz.title, exact: true }) });
const options = (page) => page.getByRole("group", { name: "Odpovědi", exact: true }).getByRole("button");

// Zapisuje všechno, co stránka o hře dostala ze serveru.
function recordStates(page) {
  const states = [];
  page.on("response", async (r) => {
    if (!r.url().includes("/api/quiz?")) return;
    const state = await r.json().catch(() => null); // tělo odpovědi zmizelo s obnovením stránky
    if (state) states.push(state);
  });
  return states;
}

test("celý kvíz od lobby po medaile v žebříčku", async ({ newPerson }) => {
  test.setTimeout(90_000);
  const teacher = await loginTeacher(newPerson);
  await teacher.getByRole("switch", { name: `Odemknout ${topic.title}`, exact: true }).click();
  await teacher.getByRole("link", { name: topic.title, exact: true }).click();

  const screen = await teacher.context().newPage();
  await screen.goto(`/#${topic.id}`);
  await quizRow(screen).getByRole("button", { name: "Projekce" }).click();
  await expect(screen.getByText("Za chvíli začínáme.")).toBeVisible();

  await quizRow(teacher).getByRole("button", { name: "Otevřít lobby" }).click();
  for (const p of players) {
    p.page = await registerStudent(newPerson, p.nick);
    p.states = recordStates(p.page);
    await p.page.getByRole("link", { name: topic.title, exact: true }).click();
    await quizRow(p.page).getByRole("button", { name: "Připojit se" }).click();
    await p.page.getByRole("button", { name: `Připojit se jako ${p.nick}` }).click();
    await expect(p.page.getByRole("heading", { name: `Jsi ve hře, ${p.nick}` })).toBeVisible();
    await expect(screen.getByRole("button", { name: `Odebrat ${p.nick}` })).toBeVisible();
  }
  await teacher.getByRole("button", { name: "Spustit hru" }).click();

  for (const [i, q] of quiz.questions.entries()) {
    const step = `Otázka ${i + 1} z ${total}`;
    await expect(screen.getByText(step)).toBeVisible();
    // Učitel správnou odpověď vidí hned, na plátně se ukázat nesmí.
    await expect(teacher.getByText(/^Správně [A-D]:/)).toBeVisible();
    await expect(screen.getByText(/^Správně [A-D]:/)).toBeHidden();

    for (const p of players) {
      await expect(p.page.getByText(step)).toBeVisible();
      if (p.nick === "Napůl" && i === Math.floor(total / 2)) {
        const score = p.page.getByRole("dialog").getByText(p.nick);
        const before = await score.innerText();
        expect(before).toMatch(/[1-9]/);
        await p.page.reload();
        await quizRow(p.page).getByRole("button", { name: "Otevřít hru" }).click();
        await expect(score).toHaveText(before);
      }
      await options(p.page).nth(p.choose(q, i)).click();
    }
    for (const p of players) {
      const verdict = p.choose(q, i) === q.answer ? "Správně" : "Tentokrát ne";
      await expect(p.page.getByRole("heading", { name: verdict, exact: true })).toBeVisible();
    }
    await teacher.getByRole("button", { name: i + 1 < total ? "Další otázka" : "Ukázat výsledky" }).click();
  }

  for (const [i, p] of players.entries()) {
    const place = screen.locator(".pod").filter({ has: screen.getByLabel(`${i + 1}. místo`) });
    await expect(place).toContainText(p.nick);
    await expect(p.page.getByText(`Tvoje místo: ${i + 1}. z ${players.length}`)).toBeVisible();

    const asked = p.states.filter((s) => s.phase === "question");
    expect(new Set(asked.map((s) => s.index)).size).toBe(total);
    for (const s of asked) for (const key of ["answer", "counts", "board"]) expect(s).not.toHaveProperty(key);
  }

  teacher.once("dialog", (d) => d.accept());
  await teacher.getByRole("button", { name: "Ukončit hru" }).click();
  const student = players[0].page;
  await expect(quizRow(student).getByText(`Vítěz: ${players[0].nick}`)).toBeVisible();

  await student.getByRole("link", { name: "Žebříček" }).click();
  const awards = ["Zlatá medaile", "Stříbrná medaile", "Dokončené opakování"]; // za nula bodů medaile není
  for (const [i, p] of players.entries()) {
    const row = student.getByRole("list", { name: "Pořadí žáků" }).getByRole("listitem").filter({ hasText: p.nick });
    await row.getByRole("button").click();
    await expect(row.getByText(`: ${quiz.title}`)).toHaveText(`${awards[i]}: ${quiz.title}`);
  }
});
