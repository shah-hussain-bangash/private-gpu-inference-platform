"use strict";

const run = document.querySelector("#run");
const start = document.querySelector("#start-demo");
const progress = document.querySelector("#run-progress");
const outcome = document.querySelector("#run-outcome");
const status = document.querySelector("#run-status");
const reportLink = document.querySelector("#report");
const steps = Object.fromEntries(
  [...document.querySelectorAll(".step")].map(step => [step.id, step]),
);

async function demo(path, options) {
  const response = await fetch(`/demo/${path}`, options);
  if (response.status === 409) {
    throw new Error("Another rehearsal is running. Wait a moment, then retry.");
  }
  if (!response.ok) {
    throw new Error("The demo could not complete this step. Try again.");
  }
  return response.json();
}

function post(path) {
  return demo(path, {method: "POST", headers: {"X-Demo-Request": "1"}});
}

function setStep(key, state, label, entries = []) {
  const step = steps[key];
  step.dataset.state = state;
  step.querySelector(".state").textContent = label;
  const results = entries.map(([term, value, language]) => {
    const pair = document.createElement("div");
    const name = document.createElement("dt");
    const content = document.createElement("dd");
    name.textContent = term;
    content.textContent = value;
    if (language) {
      content.lang = language;
      content.dir = "auto";
    }
    pair.append(name, content);
    return pair;
  });
  step.querySelector(".results").replaceChildren(...results);
}

function scores(value) {
  return [
    ["English exact matches", `${value.en.matched} / ${value.en.attempted}`],
    ["Arabic exact matches", `${value.ar.matched} / ${value.ar.attempted}`],
  ];
}

function showRelease(data) {
  setStep("regression", "blocked", "Blocked", scores(data.rejected));
  setStep("promotion", "passed", "Promoted", [
    ...scores(data.accepted),
    ["Serving after restart", data.revision_after_gateway_restart],
  ]);
  setStep("rollback", "passed", "Restored", [
    ["Serving after rollback", data.revision_after_rollback],
    ["Git revision", data.git_revision],
    ["Revision source", data.revision_source],
  ]);
  steps.rollback.querySelector(".audit").replaceChildren(...data.audit.map(event => {
    const entry = document.createElement("li");
    entry.textContent = `Generation ${event.generation} · ${event.action}`;
    return entry;
  }));
}

async function runRehearsal() {
  if (run.disabled) return;
  run.disabled = start.disabled = true;
  progress.hidden = false;
  run.textContent = "Running…";
  status.removeAttribute("data-error");
  if (reportLink.hasAttribute("href")) {
    URL.revokeObjectURL(reportLink.href);
    reportLink.removeAttribute("href");
  }
  outcome.hidden = true;
  steps.rollback.querySelector(".audit").replaceChildren();
  for (const key of Object.keys(steps)) setStep(key, "ready", "Ready");

  let phase = "probes";
  try {
    status.textContent = "Running English and Arabic probes…";
    setStep("probes", "running", "Running");
    const english = await post("inference/en");
    const arabic = await post("inference/ar");
    const matched = english.exact && arabic.exact;
    setStep("probes", matched ? "passed" : "blocked", matched ? "Matched" : "Mismatch", [
      ["English response", english.output, "en"], ["Arabic response", arabic.output, "ar"],
      ["English request ID", english.request_id], ["Arabic request ID", arabic.request_id],
    ]);
    steps.probes.open = true;
    if (!matched) {
      status.setAttribute("data-error", "");
      status.textContent = "A probe differed from its expected result. The release rehearsal did not start.";
      return;
    }

    phase = "regression";
    status.textContent = "Checking the release gate, restart, and rollback. This can take up to 75 seconds.";
    setStep(phase, "running", "Running");
    const release = await post("release");
    showRelease(release);
    steps.regression.open = true;
    const evidence = {probes: [english, arabic], release};
    reportLink.href = URL.createObjectURL(new Blob([JSON.stringify(evidence, null, 2)], {type: "application/json"}));
    document.querySelector("#summary-regression").textContent =
      `${release.rejected.ar.matched} / ${release.rejected.ar.attempted} · Blocked`;
    document.querySelector("#summary-promoted").textContent = release.revision_after_gateway_restart;
    document.querySelector("#summary-restored").textContent = release.revision_after_rollback;
    outcome.hidden = false;
    status.textContent = "Rehearsal complete. The regression was blocked and stable was restored.";
  } catch (error) {
    setStep(phase, "blocked", "Incomplete");
    status.setAttribute("data-error", "");
    status.textContent = error.message;
  } finally {
    progress.hidden = true;
    run.disabled = start.disabled = false;
    run.textContent = "Run again";
  }
}

run.hidden = start.hidden = false;
run.addEventListener("click", runRehearsal);
start.addEventListener("click", () => {
  const heading = document.querySelector("#demo-title");
  heading.focus({preventScroll: true});
  document.querySelector("#guided-demo").scrollIntoView({block: "start"});
  runRehearsal();
});
document.querySelector("#show-audit").addEventListener("click", () => {
  steps.rollback.open = true;
  steps.rollback.querySelector("summary").focus();
  steps.rollback.scrollIntoView({block: "nearest"});
});

demo("status").then(config => {
  if (config.operations_console === "/ops/operations/") {
    for (const link of document.querySelectorAll("[data-console-hash]")) {
      link.href = config.operations_console + "#" + link.dataset.consoleHash;
      link.hidden = false;
    }
    document.querySelector("#workspace-availability").hidden = true;
  }
}).catch(() => {});

demo("development-plan").then(plan => {
  window.renderDevelopmentPlan(document.querySelector("#development-plan-portal"), plan, plan.operations_console);
}).catch(() => {
  document.querySelector("#development-plan-portal").textContent = "Development plan unavailable. No acceptance status can be inferred.";
});
