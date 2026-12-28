"use strict";

const byId = (id) => document.getElementById(id);
const form = byId("checker-form");
const targets = ["reference", "answer"];
const fields = Object.fromEntries(targets.map((target) => [target, byId(target)]));
const uploads = Object.fromEntries(targets.map((target) => [target, { file: null, draft: "" }]));
let maxFileBytes = 4 * 1024 * 1024;
const allowed = new Set(["pdf", "docx", "pptx", "txt", "md", "csv"]);
let checking = null;
let importing = null;
let downloading = null;
let evaluation = null;

function updateCounts() {
  for (const target of targets) {
    byId(target + "-count").textContent = fields[target].value.length.toLocaleString() + " characters";
  }
}

function fieldError(target, message = "") {
  byId(target + "-error").textContent = message;
  if (message) fields[target].setAttribute("aria-invalid", "true");
  else fields[target].removeAttribute("aria-invalid");
}

function importStatus(target, message = "", error = false) {
  const status = byId(target + "-import-status");
  status.textContent = message;
  status.classList.toggle("error", error);
}

function syncControls() {
  const busy = Boolean(checking || importing);
  byId("check").disabled = busy;
  byId("check").classList.toggle("loading", Boolean(checking));
  byId("check-label").textContent = checking ? "Checking…" : "Check Answer";
  for (const target of targets) {
    const selected = Boolean(uploads[target].file);
    fields[target].readOnly = busy || selected;
    byId(target + "-upload").disabled = busy;
    byId(target + "-upload").textContent = selected ? "Replace file" : "Upload file";
    byId(target + "-remove").hidden = !selected;
    byId(target + "-remove").disabled = busy;
    const info = byId(target + "-file-info");
    info.hidden = !selected;
    info.textContent = selected ? uploads[target].file.name + " · " + formatSize(uploads[target].file.size) : "";
  }
}

function clearResults() {
  evaluation = null;
  if (downloading) downloading.abort();
  downloading = null;
  byId("summary").replaceChildren();
  byId("assessments").replaceChildren();
  byId("result-content").hidden = true;
  byId("empty-state").hidden = false;
  byId("request-error").hidden = true;
  byId("request-error").textContent = "";
  byId("download-status").textContent = "";
  byId("download-status").classList.remove("error");
  for (const format of ["pdf", "json"]) byId("download-" + format).disabled = false;
}

function formatSize(bytes) {
  return bytes < 1024 ? bytes + " B" : bytes < 1024 * 1024
    ? (bytes / 1024).toFixed(1) + " KB" : (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

function removeFile(target) {
  const state = uploads[target];
  if (!state.file) return;
  fields[target].value = state.draft;
  state.file = null;
  state.draft = "";
  byId(target + "-file").value = "";
  importStatus(target, "File removed. Your previous manual text was restored.");
  fieldError(target);
  clearResults();
  updateCounts();
  syncControls();
}

function cancelWork() {
  if (checking) checking.abort();
  if (importing) importing.abort();
  checking = null;
  importing = null;
  for (const target of targets) {
    byId(target + "-progress").hidden = true;
    byId(target + "-file").value = "";
  }
}

function uploadRequest(file, target, signal) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const progress = byId(target + "-progress");
    xhr.open("POST", "/api/import");
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.setRequestHeader("X-File-Name", encodeURIComponent(file.name));
    xhr.setRequestHeader("X-Document-Target", target);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        progress.value = Math.round(event.loaded / event.total * 100);
        importStatus(target, "Uploading " + file.name + " · " + progress.value + "%");
      }
    };
    xhr.upload.onload = () => {
      progress.removeAttribute("value");
      importStatus(target, "Extracting text from " + file.name + "…");
    };
    xhr.onload = () => {
      try {
        const data = JSON.parse(xhr.responseText);
        if (xhr.status >= 200 && xhr.status < 300) resolve(data.text);
        else reject(new Error(data.error || "Import failed."));
      } catch {
        reject(new Error("The server returned an invalid response."));
      }
    };
    xhr.onerror = () => reject(new Error("Cannot reach the server."));
    xhr.onabort = () => reject(new DOMException("Upload cancelled.", "AbortError"));
    signal.addEventListener("abort", () => xhr.abort(), { once: true });
    xhr.send(file);
  });
}

async function importFile(target) {
  const input = byId(target + "-file");
  const file = input.files[0];
  if (!file || importing || checking) return;
  input.value = "";
  const extension = file.name.split(".").pop().toLowerCase();
  if (!allowed.has(extension)) {
    importStatus(target, "Unsupported format. Choose PDF, DOCX, PPTX, TXT, MD or CSV.", true);
    return;
  }
  if (!file.size || file.size > maxFileBytes) {
    importStatus(target, "Choose a non-empty file no larger than " + formatSize(maxFileBytes) + ".", true);
    return;
  }
  const controller = new AbortController();
  importing = controller;
  const progress = byId(target + "-progress");
  progress.value = 0;
  progress.hidden = false;
  importStatus(target, "Uploading " + file.name + "…");
  syncControls();
  try {
    const text = await uploadRequest(file, target, controller.signal);
    if (importing !== controller) return;
    const state = uploads[target];
    if (!state.file) state.draft = fields[target].value;
    state.file = { name: file.name, size: file.size };
    fields[target].value = text;
    fieldError(target);
    clearResults();
    updateCounts();
    importStatus(target, "Text extracted. Remove or replace the file to change the source.");
  } catch (error) {
    if (importing === controller && error.name !== "AbortError") {
      importStatus(target, "Import failed. " + error.message, true);
    }
  } finally {
    if (importing === controller) {
      importing = null;
      progress.hidden = true;
      syncControls();
    }
  }
}

for (const target of targets) {
  byId(target + "-upload").addEventListener("click", () => byId(target + "-file").click());
  byId(target + "-file").addEventListener("change", () => importFile(target));
  byId(target + "-remove").addEventListener("click", () => removeFile(target));
  fields[target].addEventListener("input", () => {
    fieldError(target);
    clearResults();
    updateCounts();
  });
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function renderResults(data) {
  byId("overall-verdict").textContent = "Overall verdict · " + data.overall_verdict.replaceAll("_", " ");
  const metrics = [
    ["Total claims", data.total_claims], ["Supported", data.supported_claims],
    ["Partially supported", data.partially_supported_claims], ["Unsupported", data.unsupported_claims],
  ];
  const summary = byId("summary");
  summary.replaceChildren();
  for (const [label, value] of metrics) {
    const metric = element("div", "metric", "");
    metric.append(element("span", "", label), element("strong", "", String(value)));
    summary.append(metric);
  }
  const list = byId("assessments");
  list.replaceChildren();
  data.assessments.forEach((item, index) => {
    const labels = {
      SUPPORTED: ["SUPPORTED", "supported"],
      PARTIALLY_SUPPORTED: ["PARTIALLY SUPPORTED", "partially-supported"],
      UNSUPPORTED: ["UNSUPPORTED", "unsupported"],
    };
    const [label, style] = labels[item.verdict] || ["UNKNOWN", "unsupported"];
    const card = element("article", "assessment", "");
    const header = element("div", "assessment-header", "");
    header.append(element("span", "claim-index", "CLAIM " + String(index + 1).padStart(2, "0")),
                  element("span", "badge " + style, label));
    card.append(header, element("h3", "", item.claim),
      element("p", "detail-label", "Reference evidence"),
      element("blockquote", "evidence", item.evidence || "No relevant evidence found."),
      element("p", "detail-label", "Explanation"),
      element("p", "explanation", item.explanation));
    list.append(card);
  });
  byId("empty-state").hidden = true;
  byId("result-content").hidden = false;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (checking || importing) return;
  clearResults();
  for (const target of targets) fieldError(target, fields[target].value.trim() ? "" : "This field is required.");
  const invalid = targets.find((target) => !fields[target].value.trim());
  if (invalid) {
    fields[invalid].focus();
    return;
  }
  const snapshot = { reference: fields.reference.value, answer: fields.answer.value };
  const controller = new AbortController();
  checking = controller;
  syncControls();
  try {
    const response = await fetch("/api/check", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(snapshot), signal: controller.signal,
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Check failed.");
    if (checking === controller) {
      evaluation = snapshot;
      renderResults(data);
    }
  } catch (error) {
    if (checking === controller && error.name !== "AbortError") {
      byId("request-error").textContent = "Check failed. " + error.message;
      byId("request-error").hidden = false;
    }
  } finally {
    if (checking === controller) {
      checking = null;
      syncControls();
    }
  }
});

async function downloadReport(format) {
  if (!evaluation || downloading) return;
  const controller = new AbortController();
  downloading = controller;
  const status = byId("download-status");
  status.classList.remove("error");
  status.textContent = "Preparing " + format.toUpperCase() + " report…";
  for (const type of ["pdf", "json"]) byId("download-" + type).disabled = true;
  try {
    const response = await fetch("/api/report", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...evaluation, format }), signal: controller.signal,
    });
    if (!response.ok) {
      const data = await response.json();
      throw new Error(data.error || "Report generation failed.");
    }
    const blob = await response.blob();
    if (downloading !== controller) return;
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = format === "pdf" ? "grounded-report.pdf" : "grounded-results.json";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    status.textContent = "Report downloaded.";
  } catch (error) {
    if (downloading === controller && error.name !== "AbortError") {
      status.textContent = "Download failed. " + error.message;
      status.classList.add("error");
    }
  } finally {
    if (downloading === controller) {
      downloading = null;
      for (const type of ["pdf", "json"]) byId("download-" + type).disabled = false;
    }
  }
}

for (const format of ["pdf", "json"]) {
  byId("download-" + format).addEventListener("click", () => downloadReport(format));
}

function resetInputs() {
  cancelWork();
  form.reset();
  for (const target of targets) {
    uploads[target] = { file: null, draft: "" };
    importStatus(target);
    fieldError(target);
  }
  clearResults();
  syncControls();
  updateCounts();
}

byId("reset-button").addEventListener("click", () => {
  resetInputs();
  fields.reference.focus();
});

byId("example").addEventListener("click", () => {
  resetInputs();
  fields.reference.value = "Customers can request a refund within 30 days of purchase. Refunds are processed to the original payment method. Digital subscriptions are non-refundable after the first 7 days.";
  fields.answer.value = "Customers can request a refund within 30 days of purchase. Customers can request a refund within 60 days of purchase. Refunds are processed to the original payment method within 5 days.";
  updateCounts();
});

syncControls();
updateCounts();

fetch("/api/config").then((response) => {
  if (!response.ok) throw new Error("Configuration unavailable.");
  return response.json();
}).then((config) => {
  if (Number.isSafeInteger(config.upload_limit) && config.upload_limit > 0) {
    maxFileBytes = config.upload_limit;
    for (const target of targets) {
      byId(target + "-file-help").textContent = "PDF, DOCX, PPTX, TXT, MD, CSV · up to " + (maxFileBytes / 1024 / 1024) + " MB";
    }
  }
  byId("workspace-label").textContent = config.hosted ? "Online workspace" : "Local workspace";
  byId("privacy-label").textContent = config.hosted ? "Inputs are sent to the hosted checker for processing." : "Processed locally on this computer";
}).catch(() => {});
