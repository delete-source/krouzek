import { test } from "node:test";
import assert from "node:assert/strict";
import { missingParts } from "../src/lib/check.js";

test("klíčová slova se hledají jako celá slova", () => {
  assert.deepEqual(missingParts("t.forward(10)", ["for", "forward"]), ["for"]);
  assert.deepEqual(missingParts("elif x:", ["if", "elif"]), ["if"]);
  assert.deepEqual(missingParts("for i in x:\n    if i:\n        break", ["for", "if", "break"]), []);
});

test("ostatní části stačí kdekoli v programu", () => {
  assert.deepEqual(missingParts('t.pencolor("red")\nx[::-1]', ["color", "[::-1]", "int("]), ["int("]);
});
