import { test } from "node:test";
import assert from "node:assert/strict";
import { age } from "../src/lib/text.js";

test("věk přibude přesně v den narozenin", () => {
  assert.equal(age("2013-12-22", "2026-12-21"), 12);
  assert.equal(age("2013-12-22", "2026-12-22"), 13);
  assert.equal(age("2013-01-31", "2026-12-01"), 13);
  assert.equal(age("2012-02-29", "2026-02-28"), 13);
  assert.equal(age("2012-02-29", "2026-03-01"), 14);
  assert.equal(age(null, "2026-12-22"), null);
});
