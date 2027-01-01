export const MAX_REPORT_BYTES = 10 * 1024 * 1024;
export const MAX_REPORTS = 100;
export const MAX_COMPARE = 4;

const string = (value, fallback = "Unavailable") =>
  typeof value === "string" && value.trim() ? value.slice(0, 500) : fallback;

const numeric = (value) => {
  if (typeof value === "string" && !value.trim()) return null;
  if (typeof value !== "number" && typeof value !== "string") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : null;
};

export async function fingerprint(raw) {
  const bytes = new TextEncoder().encode(raw);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

// Only the fields needed by the workspace are retained.
export function summarize(report, name, id) {
  const p = report.provenance;
  const interpretation = report.assembly_interpretation || {};
  const metrics = interpretation.metrics || {};
  const qc = report.quality_control || {};
  const rawMetrics = report.assembly_quality?.metrics || {};
  const warnings = Array.isArray(interpretation.warnings) ? interpretation.warnings : [];
  const limitations = Array.isArray(interpretation.limitations) ? interpretation.limitations : [];
  return {
    id, name: string(name, "Untitled report"),
    generatedAt: string(report.generated_at),
    schema: string(report.report_version),
    status: string(interpretation.status, "Not included"),
    contigs: numeric(metrics.contig_count ?? qc.contig_count),
    n50: numeric(metrics.n50 ?? qc.n50),
    ambiguousRate: numeric(metrics.ns_per_100kbp ?? rawMetrics["# N's per 100 kbp"]),
    warningCount: warnings.length,
    notes: [...warnings.map((w) => w?.rationale), ...limitations]
      .filter((item) => typeof item === "string").slice(0, 30).map((item) => string(item)),
    sentinelVersion: string(p.amr_sentinel_version),
    finderVersion: string(p.amrfinderplus.software_version),
    quastVersion: string(p.quast.version),
    quastStatus: string(p.quast.status),
    databaseVersion: string(p.amrfinderplus.database_version),
    knowledgeVersion: string(p.knowledge_base.version),
    checksum: string(p.input_file.sha256),
  };
}

// This checks whether metadata is recorded. It does not verify its accuracy.
export function reviewChecklist(report) {
  const recorded = (value) => typeof value === "string" && value.trim() &&
    !["unavailable", "unknown", "not included"].includes(value.trim().toLowerCase());
  const entries = [
    ["Report schema", recorded(report.schema)],
    ["Generated timestamp", recorded(report.generatedAt)],
    ["Input SHA-256 format", typeof report.checksum === "string" && /^[a-f0-9]{64}$/i.test(report.checksum)],
    ["Sentinel version", recorded(report.sentinelVersion)],
    ["QUAST version", recorded(report.quastVersion)],
    ["AMRFinderPlus version", recorded(report.finderVersion)],
    ["Database version", recorded(report.databaseVersion)],
    ["Knowledge base version", recorded(report.knowledgeVersion)],
  ];
  return entries.map(([label, present]) => ({label, recorded: Boolean(present)}));
}

export function filterReports(reports, query = "", status = "all", order = "newest") {
  const needle = query.trim().toLocaleLowerCase();
  return reports.filter((report) => {
    const matches = [report.name, report.schema, report.status].some(
      (value) => value.toLocaleLowerCase().includes(needle)
    );
    return matches && (status === "all" || report.status === status);
  }).sort((a, b) => {
    if (order === "name") return a.name.localeCompare(b.name);
    const difference = Date.parse(b.generatedAt) - Date.parse(a.generatedAt);
    return order === "oldest" ? -difference : difference;
  });
}

export function csvCell(value) {
  let text = value == null ? "" : String(value);
  // Prevent spreadsheet applications from evaluating imported text as a formula.
  if (/^[\s]*[=+@-]/.test(text) || /^[\t\r\n]/.test(text)) text = "'" + text;
  return '"' + text.replaceAll('"', '""') + '"';
}

export function summaryCsv(reports) {
  const fields = [
    ["Report", "name"], ["Generated UTC", "generatedAt"], ["Schema", "schema"],
    ["Interpretation status", "status"], ["Contigs", "contigs"], ["N50 bp", "n50"],
    ["Ambiguous bases per 100 kbp", "ambiguousRate"], ["Review notes", "warningCount"],
    ["Input SHA-256", "checksum"],
  ];
  return [fields.map(([label]) => csvCell(label)).join(","),
    ...reports.map((report) => fields.map(([, key]) => csvCell(report[key])).join(","))]
    .join("\r\n");
}

export function readPreferences() {
  try {
    const data = JSON.parse(localStorage.getItem("sentinel-workspace-preferences") || "{}");
    return {theme: ["light", "dark", "system"].includes(data.theme) ? data.theme : "system",
      remember: data.remember === true};
  } catch {
    return {theme: "system", remember: false};
  }
}

export function writePreferences(preferences) {
  try {
    localStorage.setItem("sentinel-workspace-preferences", JSON.stringify(preferences));
    return true;
  } catch {
    return false;
  }
}

function openDatabase() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("sentinel-report-workspace", 1);
    request.onupgradeneeded = () => request.result.createObjectStore("reports", {keyPath: "id"});
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
    request.onblocked = () => reject(new Error("Local history is blocked by another tab."));
  });
}

async function transaction(mode, operation) {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const tx = db.transaction("reports", mode);
    const request = operation(tx.objectStore("reports"));
    tx.oncomplete = () => { const result = request?.result; db.close(); resolve(result); };
    tx.onerror = () => { db.close(); reject(tx.error); };
    tx.onabort = () => { db.close(); reject(tx.error || new Error("Storage operation aborted.")); };
  });
}

export const historyStore = {
  all: () => transaction("readonly", (store) => store.getAll()),
  replace: (reports) => transaction("readwrite", (store) => {
    store.clear();
    for (const report of reports) store.put(report);
  }),
  clear: () => transaction("readwrite", (store) => { store.clear(); }),
};

export function exampleReport(index = 0) {
  const today = new Date();
  today.setUTCHours(0, 0, 0, 0);
  const date = new Date(today.getTime() - index * 86400000).toISOString();
  const counts = [24, 38, 17];
  const n50 = [182000, 141000, 215000];
  return {
    program: "AMR Sentinel", report_version: "1.3", generated_at: date,
    provenance: {
      amr_sentinel_version: "0.1.0", report_schema_version: "1.3",
      analysis_timestamp_utc: date, input_file: {path: "example.txt", sha256: String(index).repeat(64)},
      amrfinderplus: {software_version: null, database_version: null, input_files: {},
        annotation_format: null, plus_mode: false, threads: 4},
      quast: {version: "Example", status: "completed"},
      knowledge_base: {name: "Example", version: "0.1.3"},
    },
    organism: {}, genome_analysis: [], quality_control: {contig_count: counts[index], n50: n50[index]},
    assembly_quality: {status: "completed", metrics: {}}, amr_detection: {},
    assembly_interpretation: {
      status: "completed", metrics: {contig_count: counts[index], n50: n50[index],
        ns_per_100kbp: [3.2, 5.1, 1.4][index]},
      thresholds: {}, warnings: [], metric_issues: {},
      limitations: ["Illustrative report. Aggregate metrics do not establish assembly correctness."],
    },
  };
}
