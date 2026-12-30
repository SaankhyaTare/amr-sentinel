"use strict";

const byId = (id) => document.getElementById(id);
const dropzone = byId("dropzone");
const input = byId("file-input");
const message = byId("message");
let loadSequence = 0;
const maxBytes = 10 * 1024 * 1024;

function text(value, fallback = "Unavailable") {
  return typeof value === "string" && value.trim() ? value.slice(0, 500) : fallback;
}

function showMessage(title, issues = []) {
  message.replaceChildren();
  if (!title) {
    message.hidden = true;
    return;
  }
  const heading = document.createElement("strong");
  heading.textContent = title;
  message.append(heading);
  if (issues.length) {
    const list = document.createElement("ul");
    for (const issue of issues.slice(0, 12)) {
      const item = document.createElement("li");
      item.textContent = text(issue.path, "$") + " · " + text(issue.message, "Invalid field");
      list.append(item);
    }
    if (issues.length > 12) {
      const more = document.createElement("li");
      more.textContent = `And ${issues.length - 12} more issues.`;
      list.append(more);
    }
    message.append(list);
  }
  message.hidden = false;
}

function rows(target, entries) {
  const container = byId(target);
  container.replaceChildren();
  for (const [label, value] of entries) {
    const row = document.createElement("div");
    const term = document.createElement("dt");
    const detail = document.createElement("dd");
    term.textContent = label;
    detail.textContent = value;
    row.append(term, detail);
    container.append(row);
  }
}

function number(value) {
  return typeof value === "number" && Number.isFinite(value) && value >= 0
    ? new Intl.NumberFormat().format(value) : "Unavailable";
}

function render(report, name) {
  const interpretation = report.assembly_interpretation || {};
  const metrics = interpretation.metrics || {};
  const qc = report.quality_control || {};
  const provenance = report.provenance;
  const grid = byId("metric-grid");
  grid.replaceChildren();
  const values = [
    ["Contigs", metrics.contig_count ?? qc.contig_count],
    ["N50 · bp", metrics.n50 ?? qc.n50],
    ["Ambiguous bases / 100 kbp", metrics.ns_per_100kbp],
  ];
  for (const [label, value] of values) {
    const card = document.createElement("article");
    card.className = "metric";
    const caption = document.createElement("span");
    caption.textContent = label;
    const figure = document.createElement("strong");
    figure.textContent = number(value);
    card.append(caption, figure);
    grid.append(card);
  }
  rows("details", [
    ["File", text(name)],
    ["Schema", text(report.report_version)],
    ["Generated (UTC)", text(report.generated_at)],
    ["QC interpretation", text(interpretation.status, "Not included")],
  ]);
  const checksum = provenance.input_file.sha256;
  rows("provenance", [
    ["Sentinel", text(provenance.amr_sentinel_version)],
    ["QUAST", text(provenance.quast.version, "Unavailable")],
    ["QUAST status", text(provenance.quast.status)],
    ["Database", text(provenance.amrfinderplus.database_version, "Unavailable")],
    ["Input SHA-256", text(checksum)],
  ]);
  const notes = byId("notes");
  notes.replaceChildren();
  const limitations = Array.isArray(interpretation.limitations) ? interpretation.limitations : [];
  const warnings = Array.isArray(interpretation.warnings) ? interpretation.warnings : [];
  const messages = [
    ...warnings.map((warning) => warning && warning.rationale),
    ...limitations,
  ].filter((value) => typeof value === "string").slice(0, 20);
  if (!messages.length) messages.push("No interpretation notes are included in this report.");
  for (const note of messages) {
    const item = document.createElement("li");
    item.textContent = text(note);
    notes.append(item);
  }
  byId("empty").hidden = true;
  byId("dashboard").hidden = false;
}

async function loadReport(raw, name, sequence) {
  try {
    const response = await fetch("/api/validate", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: raw,
    });
    const result = await response.json();
    if (sequence !== loadSequence) return;
    if (!response.ok) {
      showMessage(result.error || "Could not read the report.");
      return;
    }
    if (!result.valid) {
      showMessage("The report has structural issues.", result.issues || []);
      return;
    }
    render(JSON.parse(raw), name);
    showMessage("");
  } catch {
    if (sequence === loadSequence) showMessage("Could not load the report. Check the local viewer connection.");
  }
}

function startLoad() {
  const sequence = ++loadSequence;
  byId("dashboard").hidden = true;
  byId("empty").hidden = false;
  showMessage("");
  return sequence;
}

async function loadFile(file) {
  if (!file) return;
  const sequence = startLoad();
  if (file.size > maxBytes || file.size === 0) {
    showMessage("Choose a nonempty JSON file up to 10 MB.");
    return;
  }
  try {
    const raw = await file.text();
    if (sequence === loadSequence) await loadReport(raw, file.name, sequence);
  } catch {
    if (sequence === loadSequence) showMessage("Could not read the selected file.");
  }
}

function sampleReport() {
  const now = new Date().toISOString();
  return {
    program: "AMR Sentinel", report_version: "1.3", generated_at: now,
    provenance: {
      amr_sentinel_version: "0.1.0", report_schema_version: "1.3",
      analysis_timestamp_utc: now,
      input_file: {path: "sample.txt", sha256: "0".repeat(64)},
      amrfinderplus: {software_version: null, database_version: null, input_files: {},
        annotation_format: null, plus_mode: false, threads: 4},
      quast: {version: null, status: "completed"},
      knowledge_base: {name: "Example", version: "0.1.3"},
    },
    organism: {}, genome_analysis: [], quality_control: {contig_count: 24, n50: 182000},
    assembly_quality: {status: "completed", metrics: {}}, amr_detection: {},
    assembly_interpretation: {
      status: "completed", metrics: {contig_count: 24, n50: 182000, ns_per_100kbp: 3.2},
      thresholds: {}, warnings: [], metric_issues: {},
      limitations: ["Illustrative metrics. Aggregate statistics do not establish assembly correctness."],
    },
  };
}

byId("choose").addEventListener("click", () => input.click());
input.addEventListener("change", () => {
  loadFile(input.files[0]);
  input.value = "";
});
byId("demo").addEventListener("click", () => {
  const sequence = startLoad();
  loadReport(JSON.stringify(sampleReport()), "Sample report", sequence);
});
for (const event of ["dragenter", "dragover"]) {
  dropzone.addEventListener(event, (e) => {
    e.preventDefault();
    dropzone.classList.add("dragging");
  });
}
for (const event of ["dragleave", "drop"]) {
  dropzone.addEventListener(event, (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragging");
    if (event === "drop") loadFile(e.dataTransfer.files[0]);
  });
}
document.addEventListener("dragover", (e) => e.preventDefault());
document.addEventListener("drop", (e) => e.preventDefault());
