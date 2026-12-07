const SAMPLE_TEXT = `Example Diagnostic Laboratory

Test | Value | Unit | Reference Interval | Flag
Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Normal
WBC | 6.8 | 10^9/L | 4.0-11.0 | Normal
Platelets | 245 | 10^9/L | 150-450 | Normal`;

const state = { mode: "text", file: null };
const textArea = document.querySelector("#report-text");
const fileInput = document.querySelector("#report-pdf");
const extractButton = document.querySelector("#extract-button");
const emptyState = document.querySelector("#empty-state");
const resultContent = document.querySelector("#result-content");
const errorState = document.querySelector("#error-state");
const pdfLayout = document.querySelector("#pdf-layout");

function showMode(mode) {
  state.mode = mode;
  document.querySelectorAll(".tab").forEach((tab) => {
    const active = tab.dataset.mode === mode;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
  });
  document.querySelector("#text-input").classList.toggle("hidden", mode !== "text");
  document.querySelector("#pdf-input").classList.toggle("hidden", mode !== "pdf");
}

function resetOutput() {
  errorState.classList.add("hidden");
  resultContent.classList.add("hidden");
  emptyState.classList.remove("hidden");
  document.querySelector("#interpretation-content").classList.add("hidden");
}

function addSection(container, title, items) {
  const card = document.createElement("section");
  card.className = "interpretation-card";
  const heading = document.createElement("h3");
  heading.textContent = title;
  card.append(heading);
  items.forEach((item) => { const line = document.createElement("p"); line.textContent = item; card.append(line); });
  container.append(card);
}

function renderInterpretation(data) {
  const container = document.querySelector("#interpretation-sections");
  container.replaceChildren();
  addSection(container, "Overall assessment", [data.overall_assessment]);
  addSection(container, "Important findings", data.important_findings.length ? data.important_findings.map((item) => item.summary) : ["No supported non-normal report flags were supplied."]);
  addSection(container, "Possible explanations", data.possible_explanations.length ? data.possible_explanations.map((item) => item.statement) : ["No explanation rule is available for the supplied pattern."]);
  addSection(container, "What information is missing", data.missing_information.map((item) => item.question));
  addSection(container, "Whether follow-up is needed", [data.whether_follow_up_is_needed]);
  addSection(container, "Recommended next steps", data.recommended_next_steps);
  addSection(container, "Limitations and uncertainty", [...data.limitations_and_uncertainty, data.urgency_assessment.statement]);
  document.querySelector("#interpretation-content").classList.remove("hidden");
}

function showError(message, action) {
  emptyState.classList.add("hidden");
  resultContent.classList.add("hidden");
  errorState.replaceChildren();
  const heading = document.createElement("strong");
  heading.textContent = "Unable to extract fields.";
  errorState.append(heading, document.createElement("br"), document.createTextNode(message));
  if (action) {
    const nextStep = document.createElement("small");
    nextStep.textContent = action;
    errorState.append(document.createElement("br"), nextStep);
  }
  errorState.classList.remove("hidden");
}

function sourceLabel(result) {
  if (result.page_number != null) return `Page ${result.page_number}`;
  if (result.line_number != null) return `Source line ${result.line_number}`;
  return "Source location not provided";
}

function renderResult(data) {
  document.querySelector("#laboratory-name").textContent = data.laboratory_name || "Laboratory report";
  document.querySelector("#limitation-text").textContent = data.limitation;
  const table = document.querySelector("#result-table");
  table.replaceChildren();
  data.results.forEach((result) => {
    const row = document.createElement("div");
    row.className = "result-row";
    const testName = document.createElement("strong");
    testName.textContent = result.original_label === result.canonical_test_name ? result.canonical_test_name : `${result.canonical_test_name} (${result.original_label})`;
    const value = document.createElement("span");
    value.className = "value";
    value.textContent = `${result.original_value_text} ${result.unit}`;
    const range = document.createElement("span");
    range.textContent = `${result.reference_interval} · ${result.report_flag || "No flag"}`;
    const sourceLine = document.createElement("span");
    sourceLine.className = "source-line";
    sourceLine.textContent = sourceLabel(result);
    sourceLine.title = result.source_text;
    row.append(testName, value, range, sourceLine);
    table.append(row);
  });
  emptyState.classList.add("hidden");
  errorState.classList.add("hidden");
  resultContent.classList.remove("hidden");
}

async function readPdfAsBase64(file) {
  const dataUrl = await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("The selected PDF could not be read."));
    reader.readAsDataURL(file);
  });
  return dataUrl.split(",", 2)[1];
}

async function submit() {
  extractButton.disabled = true;
  extractButton.firstChild.textContent = "Extracting fields ";
  resetOutput();
  try {
    let endpoint = "/v1/synthetic/cbc/extractions";
    let body;
    if (state.mode === "text") {
      body = { report_text: textArea.value };
    } else {
      if (!state.file) throw new Error("Choose a synthetic text-based PDF first.");
      if (state.file.size > 20 * 1024 * 1024) throw new Error("The selected PDF exceeds the 20 MB limit.");
      endpoint = pdfLayout.value === "indian" ? "/v1/indian-cbc/pdf-extractions" : "/v1/synthetic/cbc/pdf-extractions";
      body = { file_name: state.file.name, pdf_base64: await readPdfAsBase64(state.file) };
    }
    const response = await fetch(endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail?.message || "The request could not be processed.", { cause: data.detail?.action });
    renderResult(data);
    if (state.mode === "text") {
      const interpretationResponse = await fetch("/v1/synthetic/cbc/interpretations", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ report_text: textArea.value }) });
      const interpretation = await interpretationResponse.json();
      if (!interpretationResponse.ok) throw new Error(interpretation.detail?.message || "The explanation could not be generated.");
      renderInterpretation(interpretation);
    } else {
      const interpretationResponse = await fetch(pdfLayout.value === "indian" ? "/v1/indian-cbc/pdf-interpretations" : "/v1/synthetic/cbc/pdf-interpretations", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ file_name: state.file.name, pdf_base64: await readPdfAsBase64(state.file) }) });
      const interpretation = await interpretationResponse.json();
      if (!interpretationResponse.ok) throw new Error(interpretation.detail?.message || "The explanation could not be generated.");
      renderInterpretation(interpretation);
    }
  } catch (error) {
    showError(error.message, error.cause);
  } finally {
    extractButton.disabled = false;
    extractButton.firstChild.textContent = "Extract structured fields ";
  }
}

document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => showMode(tab.dataset.mode)));
document.querySelector("#load-sample").addEventListener("click", () => { textArea.value = SAMPLE_TEXT; resetOutput(); });
fileInput.addEventListener("change", () => { state.file = fileInput.files[0] || null; document.querySelector("#file-name").textContent = state.file ? state.file.name : "No file selected"; resetOutput(); });
extractButton.addEventListener("click", submit);
fetch("/health").then((response) => { if (!response.ok) throw new Error(); document.querySelector("#service-status").textContent = "Local service ready"; }).catch(() => { document.querySelector("#service-status").textContent = "Service unavailable"; });
