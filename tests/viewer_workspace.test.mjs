import test from "node:test";
import assert from "node:assert/strict";
import {
  csvCell, exampleReport, filterReports, fingerprint, summarize, summaryCsv, reviewChecklist,
} from "../amr_sentinel/viewer_assets/workspace.mjs";

test("summary retains aggregate metadata and excludes original report contents", () => {
  const report = exampleReport(0);
  report.amr_detection = {private_field: "not retained"};
  const summary = summarize(report, "example.json", "a".repeat(64));
  assert.equal(summary.contigs, 24);
  assert.equal(summary.n50, 182000);
  assert.equal(summary.ambiguousRate, 3.2);
  assert.equal(summary.status, "completed");
  assert.equal(JSON.stringify(summary).includes("private_field"), false);
});

test("filtering and sorting do not mutate the library", () => {
  const reports = [
    {name: "Beta", schema: "1.3", status: "partial", generatedAt: "2025-01-01"},
    {name: "Alpha", schema: "1.2", status: "completed", generatedAt: "2026-01-01"},
  ];
  assert.deepEqual(filterReports(reports, "alpha").map((r) => r.name), ["Alpha"]);
  assert.deepEqual(filterReports(reports, "", "partial").map((r) => r.name), ["Beta"]);
  assert.deepEqual(filterReports(reports).map((r) => r.name), ["Alpha", "Beta"]);
  assert.equal(reports[0].name, "Beta");
});

test("CSV escapes quotes and spreadsheet formulas", () => {
  assert.equal(csvCell('=1+1'), '"\'=1+1"');
  assert.equal(csvCell('a"b'), '"a""b"');
  const csv = summaryCsv([{name: "=SUM(1,2)", contigs: 5}]);
  assert.ok(csv.includes('"\'=SUM(1,2)"'));
});

test("fingerprints are stable and distinguish content", async () => {
  assert.equal(await fingerprint("a"), await fingerprint("a"));
  assert.notEqual(await fingerprint("a"), await fingerprint("b"));
});

test("documentation checklist distinguishes recorded metadata from verification", () => {
  const report = exampleReport(0);
  const summary = summarize(report, "example.json", "a".repeat(64));
  const checklist = reviewChecklist(summary);
  assert.equal(checklist.find((item) => item.label === "Input SHA-256 format").recorded, true);
  assert.equal(checklist.find((item) => item.label === "AMRFinderPlus version").recorded, false);
  assert.equal(reviewChecklist({...summary, checksum: "invalid"})
    .find((item) => item.label === "Input SHA-256 format").recorded, false);
});
