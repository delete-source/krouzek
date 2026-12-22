import { expect } from "@playwright/test";
import { content, loginTeacher, post, registerStudent, test } from "./helpers.js";

test("žák se k docházce a osobním údajům nedostane", async ({ newPerson }) => {
  const person = { name: "Zkušební Osoba", email: "rodic@example.com", born: "2014-05-06" };
  const teacher = await loginTeacher(newPerson);
  const student = await registerStudent(newPerson, "Zvědavec");
  const added = await post(teacher, "/api/admin/attendance", { action: "add_student", ...person });
  const { id } = (await added.json()).students[0];
  await post(teacher, "/api/admin/attendance", { action: "link", id, nick: "Zvědavec" });
  const full = await (await teacher.request.get("/api/admin/attendance")).json();
  expect(full.students).toEqual([{ id, nick: "Zvědavec", ...person }]);

  expect((await student.request.get("/api/admin/attendance")).status()).toBe(401);
  expect((await post(student, "/api/admin/attendance", { action: "delete_student", id })).status()).toBe(401);

  const quizId = content.topics.flatMap((t) => t.quizzes ?? [])[0].id;
  const seen = [];
  for (const url of ["account/me", "admin/me", "topics", "board", "progress", "admin/progress", `quiz?id=${quizId}`])
    seen.push(await (await student.request.get(`/api/${url}`)).text());
  await student.goto("/#dochazka");
  await expect(student.getByRole("link", { name: "Žebříček" })).toBeVisible();
  await expect(student.getByRole("link", { name: "Docházka" })).toHaveCount(0);
  seen.push(await student.content());
  await student.getByRole("link", { name: "Žebříček" }).click();
  await expect(student.getByRole("button", { name: "Zvědavec" }).last()).toBeVisible();
  seen.push(await student.content());
  for (const secret of Object.values(person)) expect(seen.join("\n")).not.toContain(secret);
});
