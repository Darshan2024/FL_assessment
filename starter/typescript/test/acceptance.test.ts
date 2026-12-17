/**
 * Acceptance tests for the Helios Delivery Date Service.
 *
 * Every case lives in data/acceptance_cases.json — the same file the Python
 * starter uses, and the same file we grade against. Two of the eleven cases are
 * marked `open`: they have no expected value because they are judgement calls.
 * Write your own assertion for those and record the reasoning in your write-up.
 *
 *   npm install
 *   npm test
 *
 * Most of them fail on a clean checkout. Closing them is the job.
 */
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { loadAcceptanceCases } from "../src/data.ts";
import { quote } from "../src/service.ts";

const cases = loadAcceptanceCases();
const closed = cases.filter((c) => !c.open);
const open = cases.filter((c) => c.open);

describe("order-level estimated delivery date", () => {
  for (const c of closed) {
    it(`${c.case_id} — ${c.name}`, () => {
      const result = quote(c.request);
      assert.notEqual(result.order_edd, null, "the service returned no date");
      assert.equal(result.order_edd, c.expected_order_edd, c.notes);
    });
  }
});

describe("no line is silently dropped", () => {
  for (const c of closed) {
    it(`${c.case_id}`, () => {
      assert.equal(quote(c.request).lines.length, c.request.lines.length);
    });
  }
});

describe("open cases — replace these with the behaviour you chose", () => {
  for (const c of open) {
    it(`${c.case_id} — ${c.name}`, () => {
      assert.ok(quote(c.request), c.notes);
    });
  }
});

it("repeated calls are stable", () => {
  const c = cases.find((x) => x.case_id === "D1")!;
  const first = quote(c.request);
  const second = quote(c.request);
  assert.equal(first.order_edd, second.order_edd);
  assert.deepEqual(
    first.lines.map((l) => l.ship_from_warehouse),
    second.lines.map((l) => l.ship_from_warehouse),
  );
});
