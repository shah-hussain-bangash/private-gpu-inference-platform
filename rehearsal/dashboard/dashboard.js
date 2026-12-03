const prompts = {
  en: "Return exactly the word approved with no punctuation.",
  ar: "أجب بكلمة موافق فقط دون علامات ترقيم.",
};
const byId = (id) => document.getElementById(id);
const gatewayState = byId("gateway-state");
const requestCount = byId("request-count");
const inferenceButton = byId("run-inference");
const releaseButton = byId("run-release");
const languages = document.querySelectorAll('input[name="language"]');

async function api(path, method = "GET") {
  const response = await fetch(path, {
    method,
    cache: "no-store",
    headers: method === "POST" ? { "X-Demo-Request": "1" } : {},
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "The gateway returned an error.");
  }
  return data;
}

function addEvent(label, verdict, error = false) {
  const entry = document.createElement("li");
  const clock = document.createElement("time");
  const detail = document.createElement("span");
  const status = document.createElement("span");
  const now = new Date();
  clock.dateTime = now.toISOString();
  clock.textContent = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  detail.textContent = label;
  status.textContent = verdict;
  status.className = error ? "error-text" : "event-result";
  entry.append(clock, detail, status);
  byId("empty-activity").hidden = true;
  const events = byId("events");
  events.prepend(entry);
  if (events.children.length > 12) events.lastElementChild.remove();
}

async function refreshStatus() {
  try {
    const result = await api("/demo/status");
    gatewayState.textContent = result.ready ? "Ready" : "Unavailable";
    gatewayState.className = result.ready ? "state ready" : "state error";
    requestCount.textContent = result.completed.toLocaleString();
    if (result.operations_console) {
      const operations = byId("operations-console");
      operations.href = result.operations_console;
      operations.hidden = false;
    }
  } catch {
    gatewayState.textContent = "Disconnected";
    gatewayState.className = "state error";
    requestCount.textContent = "—";
  }
}

for (const radio of languages) {
  radio.addEventListener("change", () => {
    byId("prompt").textContent = prompts[radio.value];
    byId("prompt").lang = radio.value;
  });
}

inferenceButton.addEventListener("click", async () => {
  const language = [...languages].find((radio) => radio.checked).value;
  const label = language === "en" ? "English request" : "Arabic request";
  const output = byId("output");
  const meta = byId("inference-meta");
  inferenceButton.disabled = true;
  languages.forEach((radio) => { radio.disabled = true; });
  output.textContent = "Waiting for the gateway…";
  output.className = "";
  output.lang = language;
  meta.textContent = "";
  try {
    const result = await api("/demo/inference/" + language, "POST");
    output.textContent = result.output;
    const verdict = result.exact ? "Exact match" : "Answer mismatch";
    output.className = result.exact ? "" : "error-text";
    meta.textContent = [verdict, result.elapsed_ms + " ms", result.revision].join(" · ");
    meta.title = "Request ID " + result.request_id;
    addEvent(label, verdict, !result.exact);
  } catch (error) {
    output.textContent = error.message;
    output.className = "error-text";
    addEvent(label, "Failed", true);
  } finally {
    inferenceButton.disabled = false;
    languages.forEach((radio) => { radio.disabled = false; });
    await refreshStatus();
  }
});

releaseButton.addEventListener("click", async () => {
  const summary = byId("release-summary");
  const steps = [...byId("release-steps").querySelectorAll("small")];
  releaseButton.disabled = true;
  summary.classList.remove("error-text");
  summary.textContent = "Running bilingual validation, promotion, restart, and rollback…";
  for (const step of steps) {
    step.className = "";
    step.textContent = "Running";
  }
  try {
    const result = await api("/demo/release", "POST");
    const rejected = result.rejected.ar;
    const accepted = result.accepted.en.matched + result.accepted.ar.matched;
    const attempted = result.accepted.en.attempted + result.accepted.ar.attempted;
    const values = [
      "Blocked · Arabic " + rejected.matched + "/" + rejected.attempted,
      "Promoted · " + accepted + "/" + attempted,
      "Recovered · " + result.revision_after_gateway_restart,
      "Restored · " + result.revision_after_rollback,
    ];
    steps.forEach((step, index) => {
      step.className = "passed";
      step.textContent = values[index];
    });
    summary.textContent = "Rehearsal passed. " + result.audit.length + " release events were recorded.";
    addEvent("Bilingual model release rehearsal", "Passed");
  } catch (error) {
    summary.textContent = error.message;
    summary.classList.add("error-text");
    for (const step of steps) step.textContent = "Unverified";
    addEvent("Bilingual model release rehearsal", "Failed", true);
  } finally {
    releaseButton.disabled = false;
  }
});

byId("refresh").addEventListener("click", refreshStatus);
refreshStatus();
