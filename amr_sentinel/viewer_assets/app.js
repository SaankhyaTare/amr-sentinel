import {
  MAX_REPORT_BYTES, MAX_REPORTS, MAX_COMPARE, fingerprint, summarize, filterReports,
  summaryCsv, readPreferences, writePreferences, historyStore, exampleReport, reviewChecklist,
} from "/workspace.mjs";

const $ = (id) => document.getElementById(id);
const state = {reports: [], selected: new Set(), preferences: readPreferences(), view: "overview", detail: null};
let saveQueue = Promise.resolve();
const media = matchMedia("(prefers-color-scheme: dark)");

function element(tag, value = "", className = "") {
  const node = document.createElement(tag);
  if (value !== "") node.textContent = value;
  if (className) node.className = className;
  return node;
}
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS(svg.namespaceURI, "use");
  svg.setAttribute("aria-hidden", "true");
  use.setAttribute("href", "#i-" + name);
  svg.append(use);
  return svg;
}
function notice(message, error = false, issues = []) {
  const box = $("notice");
  box.replaceChildren();
  if (!message) { box.hidden = true; return; }
  box.className = "notice" + (error ? " error" : "");
  const row = element("div", "", "selection-bar");
  row.append(element("strong", message));
  const close = element("button", "Dismiss", "button subtle");
  close.addEventListener("click", () => { box.hidden = true; });
  row.append(close);
  box.append(row);
  if (issues.length) {
    const list = element("ul");
    for (const issue of issues.slice(0, 12)) list.append(element("li", issue));
    if (issues.length > 12) list.append(element("li", `And ${issues.length - 12} more.`));
    box.append(list);
  }
  box.hidden = false;
}
function formatNumber(value) {
  return typeof value === "number" && Number.isFinite(value)
    ? new Intl.NumberFormat().format(value) : "Unavailable";
}
function dateText(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Unavailable" :
    date.toLocaleString(undefined, {timeZone: "UTC", dateStyle: "medium", timeStyle: "short"}) + " UTC";
}
function statusBadge(status) {
  const badge = element("span", status, "badge");
  if (["completed", "partial", "unavailable"].includes(status)) badge.classList.add(status);
  return badge;
}
function stat(label, value, hint) {
  const card = element("article", "", "stat");
  card.append(element("small", label), element("strong", value), element("span", hint));
  return card;
}
function linkReport(report) {
  const link = element("a", report.name, "report-link");
  link.href = "#report/" + report.id;
  return link;
}
function applyTheme() {
  const theme = state.preferences.theme;
  document.documentElement.dataset.theme = theme === "system" ? (media.matches ? "dark" : "light") : theme;
  $("theme").value = theme;
}
function persist() {
  if (!state.preferences.remember) return;
  const snapshot = structuredClone(state.reports);
  saveQueue = saveQueue.then(() => historyStore.replace(snapshot)).catch(() => {
    notice("Could not save local history. Check browser storage settings.", true);
  });
}
function update() {
  $("nav-count").textContent = String(state.reports.length);
  for (const id of state.selected) {
    if (!state.reports.some((report) => report.id === id)) state.selected.delete(id);
  }
  renderOverview();
  renderLibrary();
  renderCompare();
  if (state.view === "detail") renderDetail();
}
function renderOverview() {
  const reports = state.reports;
  const schemas = new Set(reports.map((r) => r.schema)).size;
  const review = reports.filter((r) => r.warningCount > 0).length;
  const complete = reports.filter((r) => r.status === "completed").length;
  $("overview-stats").replaceChildren(
    stat("Reports", formatNumber(reports.length), "In workspace"),
    stat("Schemas", formatNumber(schemas), "Versions represented"),
    stat("QC complete", formatNumber(complete), "Interpretation status"),
    stat("Reports with notes", formatNumber(review), "Review flags"),
  );
  const recent = $("recent");
  recent.replaceChildren();
  const ordered = filterReports(reports);
  if (!ordered.length) recent.append(element("div", "Import a report to get started.", "empty-state"));
  for (const report of ordered.slice(0, 5)) {
    const row = element("div", "", "recent-row");
    const label = element("div");
    label.append(linkReport(report), element("small", dateText(report.generatedAt)));
    row.append(label, statusBadge(report.status));
    recent.append(row);
  }
  const chart = $("status-chart");
  chart.replaceChildren();
  if (!reports.length) {
    chart.append(element("div", "Quality status appears after import.", "empty-state"));
    return;
  }
  for (const status of ["completed", "partial", "unavailable", "Not included"]) {
    const count = reports.filter((r) => r.status === status).length;
    const row = element("div", "", "chart-row");
    const meter = element("meter");
    meter.min = 0; meter.max = reports.length; meter.value = count;
    meter.setAttribute("aria-label", status + " reports");
    row.append(element("span", status), meter, element("strong", String(count)));
    chart.append(row);
  }
}
function visibleReports() {
  return filterReports(state.reports, $("search").value, $("status-filter").value, $("sort").value);
}
function renderLibrary() {
  const body = $("library-body");
  body.replaceChildren();
  const reports = visibleReports();
  $("library-empty").hidden = reports.length > 0;
  for (const report of reports) {
    const row = element("tr");
    const select = element("input");
    select.type = "checkbox";
    select.id = "select-" + report.id;
    select.checked = state.selected.has(report.id);
    select.disabled = !select.checked && state.selected.size >= MAX_COMPARE;
    select.setAttribute("aria-label", "Select " + report.name + " for comparison");
    select.addEventListener("change", () => {
      if (select.checked) state.selected.add(report.id); else state.selected.delete(report.id);
      renderLibrary(); renderCompare();
      $("select-" + report.id)?.focus();
    });
    const cell = element("td"); cell.append(select);
    const name = element("td"); name.append(linkReport(report));
    const status = element("td"); status.append(statusBadge(report.status));
    row.append(cell, name, element("td", dateText(report.generatedAt)), element("td", report.schema), status);
    body.append(row);
  }
  $("selection-count").textContent = `${state.selected.size} of ${MAX_COMPARE} selected`;
  $("compare-selected").disabled = state.selected.size < 2;
  $("clear-selection").disabled = state.selected.size === 0;
  $("export-library").disabled = !state.reports.length;
  $("clear-library").disabled = !state.reports.length;
}
function rows(target, entries) {
  const list = $(target);
  list.replaceChildren();
  for (const [label, value] of entries) {
    const row = element("div");
    row.append(element("dt", label), element("dd", value));
    list.append(row);
  }
}
function currentReport() { return state.reports.find((r) => r.id === state.detail); }
function renderDetail() {
  const report = currentReport();
  if (!report) return;
  $("detail-title").textContent = report.name;
  $("detail-subtitle").textContent = dateText(report.generatedAt) + " · Schema " + report.schema;
  $("detail-metrics").replaceChildren(
    stat("Contigs", formatNumber(report.contigs), "Assembly metric"),
    stat("N50", formatNumber(report.n50), "Base pairs"),
    stat("Ambiguous rate", formatNumber(report.ambiguousRate), "Per 100 kbp"),
    stat("QC status", report.status, "Interpretation"),
  );
  rows("detail-provenance", [
    ["Sentinel", report.sentinelVersion], ["QUAST", report.quastVersion],
    ["QUAST status", report.quastStatus], ["Database", report.databaseVersion],
    ["Knowledge base", report.knowledgeVersion], ["Input SHA-256", report.checksum],
  ]);
  const notes = $("detail-notes");
  notes.replaceChildren();
  for (const note of report.notes.length ? report.notes : ["No quality notes included."]) {
    notes.append(element("li", note));
  }
  const checklist = $("detail-checklist");
  checklist.replaceChildren();
  for (const item of reviewChecklist(report)) {
    const row = element("li");
    row.append(element("span", item.label),
      element("span", item.recorded ? "Recorded" : "Not recorded",
        "badge " + (item.recorded ? "completed" : "unavailable")));
    checklist.append(row);
  }
}
function comparison() { return state.reports.filter((r) => state.selected.has(r.id)); }
function renderCompare() {
  const reports = comparison();
  const table = $("compare-table");
  table.replaceChildren();
  const ready = reports.length >= 2;
  table.hidden = !ready;
  $("compare-empty").hidden = ready;
  $("export-compare").disabled = !ready;
  if (!ready) return;
  const head = element("thead"), header = element("tr");
  header.append(element("th", "Metric"));
  for (const report of reports) header.append(element("th", report.name));
  head.append(header);
  const body = element("tbody");
  for (const [label, get] of [
    ["Schema", (r) => r.schema], ["QC status", (r) => r.status],
    ["Contigs", (r) => formatNumber(r.contigs)], ["N50 · bp", (r) => formatNumber(r.n50)],
    ["Ambiguous / 100 kbp", (r) => formatNumber(r.ambiguousRate)],
    ["Review notes", (r) => formatNumber(r.warningCount)],
  ]) {
    const row = element("tr");
    const labelCell = element("th", label); labelCell.scope = "row"; row.append(labelCell);
    for (const report of reports) row.append(element("td", get(report)));
    body.append(row);
  }
  table.append(head, body);
}
function navigate() {
  const [route, id] = location.hash.slice(1).split("/");
  let view = ["overview", "library", "compare", "settings"].includes(route) ? route : "overview";
  state.detail = null;
  if (route === "report" && id) {
    if (state.reports.some((r) => r.id === id)) { view = "detail"; state.detail = id; }
    else { view = "library"; notice("This report is not in the current workspace.", true); }
  }
  state.view = view;
  for (const section of document.querySelectorAll(".view")) section.hidden = section.id !== "view-" + view;
  const nav = view === "detail" ? "library" : view;
  for (const link of document.querySelectorAll("[data-nav]")) {
    if (link.dataset.nav === nav) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  $("crumb").textContent = {overview: "Overview", library: "Report library", compare: "Compare",
    settings: "Settings", detail: "Report details"}[view];
  closeMenu();
  if (view === "detail") renderDetail();
  if (view === "library") renderLibrary();
  if (view === "compare") renderCompare();
  window.scrollTo(0, 0);
}
function closeMenu() {
  document.body.classList.remove("nav-open");
  $("backdrop").hidden = true;
  $("menu").setAttribute("aria-expanded", "false");
}
async function addRaw(raw, name) {
  const response = await fetch("/api/validate", {
    method: "POST", headers: {"Content-Type": "application/json"}, body: raw,
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Could not validate report.");
  if (!result.valid) throw new Error(result.issues.map((i) => i.path + " · " + i.message).join("\n"));
  const id = await fingerprint(raw);
  if (state.reports.some((r) => r.id === id)) return "duplicate";
  if (state.reports.length >= MAX_REPORTS) throw new Error("Workspace limit of 100 reports reached.");
  state.reports.push(summarize(JSON.parse(raw), name, id));
  return "added";
}
let importing = false;
async function importFiles(files) {
  if (importing || !files.length) return;
  importing = true;
  $("import").disabled = true;
  const errors = [];
  let added = 0, duplicates = 0;
  try {
    for (const file of files) {
      try {
        if (!file.size || file.size > MAX_REPORT_BYTES) throw new Error("File must be 1 byte to 10 MB.");
        const result = await addRaw(await file.text(), file.name);
        if (result === "added") added++; else duplicates++;
      } catch (error) { errors.push(file.name + " · " + error.message.slice(0, 400)); }
    }
    update(); persist();
    location.hash = "library";
    const message = `Imported ${added} report(s). ${duplicates} duplicate(s) skipped.`;
    notice(message, errors.length > 0, errors);
  } finally { importing = false; $("import").disabled = false; }
}
async function loadExamples() {
  if (importing) return;
  importing = true;
  $("load-examples").disabled = true;
  try {
    let added = 0;
    for (let i = 0; i < 3; i++) {
      if (await addRaw(JSON.stringify(exampleReport(i)), `Example 0${i + 1}.json`) === "added") added++;
    }
    update(); persist();
    notice(`Added ${added} illustrative reports.`);
  } catch (error) { update(); persist(); notice(error.message, true); }
  finally { importing = false; $("load-examples").disabled = false; }
}
function download(name, content, type) {
  const url = URL.createObjectURL(new Blob([content], {type}));
  const link = element("a");
  link.href = url; link.download = name; document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function confirmAction(title, message) {
  const dialog = $("confirm-dialog");
  $("confirm-title").textContent = title;
  $("confirm-text").textContent = message;
  dialog.returnValue = "";
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "yes"), {once: true});
    dialog.showModal();
  });
}
async function clearLibrary() {
  if (!await confirmAction("Clear workspace?", "Remove all summaries from this workspace and its saved history?")) return;
  state.reports = []; state.selected.clear(); update(); persist();
  if (state.view === "detail") location.hash = "library";
  notice("Workspace cleared.");
}
function setPreferences() {
  if (!writePreferences(state.preferences)) notice("Browser preferences could not be saved.", true);
}
async function setRemember(enabled) {
  $("remember").disabled = true;
  const previous = state.preferences.remember;
  if (!enabled) state.preferences.remember = false;
  try {
    await saveQueue;
    if (enabled) await historyStore.replace(state.reports);
    else await historyStore.clear();
    state.preferences.remember = enabled;
    setPreferences();
    notice(enabled ? "Local history enabled. Only summaries are saved." : "Saved history cleared.");
  } catch {
    state.preferences.remember = previous;
    notice("Could not update local history.", true);
  }
  finally { $("remember").checked = state.preferences.remember; $("remember").disabled = false; }
}
async function init() {
  applyTheme();
  $("remember").checked = state.preferences.remember;
  if (state.preferences.remember) {
    try {
      const saved = await historyStore.all();
      state.reports = saved.filter((r) => r && typeof r.id === "string" &&
        /^[a-f0-9]{64}$/.test(r.id) && typeof r.name === "string" &&
        typeof r.schema === "string" && typeof r.status === "string" &&
        Array.isArray(r.notes)).slice(0, MAX_REPORTS);
    } catch {
      state.preferences.remember = false; setPreferences(); $("remember").checked = false;
      notice("Saved history could not be opened.", true);
    }
  }
  update(); navigate();
}
$("import").addEventListener("click", () => $("file-input").click());
document.querySelector(".skip-link").addEventListener("click", (event) => {
  event.preventDefault(); $("main").focus();
});
for (const button of document.querySelectorAll('[data-action="import"]')) {
  button.addEventListener("click", () => $("file-input").click());
}
$("file-input").addEventListener("change", (event) => {
  const files = Array.from(event.target.files);
  event.target.value = "";
  importFiles(files);
});
$("load-examples").addEventListener("click", loadExamples);
for (const id of ["search", "status-filter", "sort"]) $(id).addEventListener("input", renderLibrary);
$("clear-selection").addEventListener("click", () => { state.selected.clear(); renderLibrary(); renderCompare(); });
$("compare-selected").addEventListener("click", () => { location.hash = "compare"; });
$("export-library").addEventListener("click", () => download("sentinel-summaries.csv", summaryCsv(visibleReports()), "text/csv"));
$("export-compare").addEventListener("click", () => download("sentinel-comparison.csv", summaryCsv(comparison()), "text/csv"));
$("export-detail").addEventListener("click", () => {
  const report = currentReport();
  if (report) download("sentinel-summary.json", JSON.stringify(report, null, 2), "application/json");
});
$("remove-detail").addEventListener("click", async () => {
  const report = currentReport();
  if (!report || !await confirmAction("Remove report?", "Remove this summary from the workspace?")) return;
  state.reports = state.reports.filter((r) => r.id !== report.id);
  state.selected.delete(report.id); state.detail = null; state.view = "library";
  update(); persist(); location.hash = "library"; notice("Report removed.");
});
$("clear-library").addEventListener("click", clearLibrary);
$("theme").addEventListener("change", (event) => {
  state.preferences.theme = event.target.value; applyTheme(); setPreferences();
});
media.addEventListener("change", applyTheme);
$("remember").addEventListener("change", (event) => setRemember(event.target.checked));
$("clear-history").addEventListener("click", async () => {
  if (await confirmAction("Clear saved history?", "Delete saved summaries and turn off local history?")) await setRemember(false);
});
$("cancel-confirm").addEventListener("click", () => $("confirm-dialog").close("no"));
$("accept-confirm").addEventListener("click", () => $("confirm-dialog").close("yes"));
$("menu").addEventListener("click", () => {
  document.body.classList.add("nav-open"); $("backdrop").hidden = false;
  $("menu").setAttribute("aria-expanded", "true");
});
$("backdrop").addEventListener("click", closeMenu);
document.addEventListener("keydown", (event) => { if (event.key === "Escape") closeMenu(); });
document.addEventListener("dragover", (event) => { if (event.dataTransfer.types.includes("Files")) event.preventDefault(); });
document.addEventListener("drop", (event) => {
  if (event.dataTransfer.types.includes("Files")) {
    event.preventDefault(); importFiles(Array.from(event.dataTransfer.files));
  }
});
window.addEventListener("hashchange", navigate);
init();
