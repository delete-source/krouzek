import { test } from "node:test";
import assert from "node:assert/strict";
import { lintWarnings } from "../src/lib/lint.js";

const badCondition = (src) => lintWarnings(src).some((f) => f.text.startsWith("V podmínce"));

test("jedno = v podmínce se označí", () => {
  for (const src of [
    "if vek = 3:",
    "if vek = 3",
    "elif vek = 3:",
    "while vek=3:",
    "if (vek = 3):",
    "if(vek = 3):",
    "if a == 1 and (vek = 3):",
    "if seznam[1:2] = x:",
    'if jmeno = "a:b":',
  ])
    assert.ok(badCondition(src), src);
});

test("správná podmínka se neoznačí", () => {
  for (const src of [
    "if vek > 3: x = 1",
    'if vek > 3: print("a", end="")',
    "if vek == 3:",
    "if vek >= 3 and vek <= 5 and vek != 4:",
    "if (n := 3) > 2:",
    "if n := 3:",
    "while max(cisla, key=len) > 3:",
    "if (max(cisla, key=len)):",
    "if seznam[1:2] == x: y = 1",
    "if {1: 2} == x: y = 1",
    "if vek == 3:  # x = 3",
    "iffy = 3",
  ])
    assert.ok(!badCondition(src), src);
});
