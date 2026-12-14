// Run with:  node --test tests/engine.test.mjs
// Asserts the browser engine gives exactly the same verdicts as the Python one.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { analyze, checkLink } = require("../web/engine.js");
const load = (p) => JSON.parse(readFileSync(new URL(p, import.meta.url), "utf8"));
const rules = load("../secondlook/rules.json");
const cases = load("./cases.json");

for (const c of cases) {
  test(c.name, () => {
    const r = analyze(c.text, rules);
    assert.deepEqual(r.findings.map((f) => f.id).sort(), [...c.ids].sort());
    assert.equal(r.level, c.level);
  });
}

test("official domains pass, lookalikes do not", () => {
  assert.deepEqual(checkLink("https://www.paypal.com/signin", rules.links), []);
  assert.ok(checkLink("paypa1.com/login", rules.links).includes("link_lookalike"));
  assert.ok(!checkLink("https://purchase.example.com", rules.links).includes("link_lookalike"));
});
