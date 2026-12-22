import { test } from "node:test";
import assert from "node:assert/strict";
import { OUT_MAX, trimOutput } from "../src/lib/output.js";

const size = (items) => items.reduce((n, x) => n + (x.text?.length ?? 0), 0);

test("krátký výpis se nemění", () => {
  const items = [{ t: "text", text: "Ahoj\n", cls: "" }];
  assert.equal(trimOutput(items), 5);
  assert.deepEqual(items, [{ t: "text", text: "Ahoj\n", cls: "" }]);
});

test("z jedné dlouhé položky zbude konec a poznámka", () => {
  const items = [{ t: "text", text: "x".repeat(900_000) + "konec", cls: "" }];
  assert.equal(trimOutput(items), OUT_MAX);
  assert.match(items[0].text, /Starší výpis/);
  assert.equal(items[1].text.length, OUT_MAX);
  assert.ok(items[1].text.endsWith("konec"));
});

test("limit platí pro součet položek a poznámka se neopakuje", () => {
  const items = [];
  for (let i = 0; i < 9000; i++) {
    items.push({ t: "text", text: "otázka ", cls: "" }, { t: "text", text: "odpověď\n", cls: "in" });
    if (i % 1000 === 0) trimOutput(items);
  }
  items.push({ t: "text", text: "x".repeat(OUT_MAX - 10), cls: "" });
  trimOutput(items);
  items.push({ t: "text", text: "x".repeat(20), cls: "in" }, { t: "input", id: 1 });
  trimOutput(items);
  assert.ok(size(items) < OUT_MAX + 200);
  assert.equal(items.filter((x) => /Starší výpis/.test(x.text)).length, 1);
  assert.equal(items.at(-1).t, "input");
});
