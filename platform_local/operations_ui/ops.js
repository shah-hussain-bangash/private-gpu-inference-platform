const el = (id) => document.getElementById(id);
let base = new URL("../", window.location.href);
let token = "";
let demoSignedIn = false;
let browserSession = false;
let flags = {};
let dashboardControls = null;
let dashboardControlsRequest = 0;
let currentPermissions = {read: false, operate: false, validate: false, promote: false};
let budgetDirty = false;
let budgetVersion = 0;
let documentReviewCases = [];
let selectedDocumentReview = null;
let documentReviewVersion = null;


let overview;
let overviewIncidents = null;
let overviewOpenGates = null;
let incidentSnapshot = null;
let incidentSelection = null;
let auditCursors = [0];
let busy = false;
let refreshing = false;
let refreshError = "";
let benchmarkReports = [];
let selectedRequest = null;
let workstationArchive;
let loadingWorkstation = false;
let qualityEvents = [];
let qualitySelection = null;
let qualityComparison = null;
let loadingQuality = false;
let pendingRoute;
const dateText = (value) => new Date(value).toLocaleString([], { dateStyle: "short", timeStyle: "short" });
const clockText = (value) => new Date(value).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"});

function notice(text, isError = false) {
  const item = el("message");
  item.hidden = !text;
  item.textContent = text;
  item.classList.toggle("error", isError);
}

function showTelemetryState(state, label) {
  const badge = el("telemetry-state");
  badge.dataset.state = state;
  badge.textContent = label;
  if (!overview && state !== "live") {
    el("traffic-empty").textContent = label;
    el("traffic").setAttribute("aria-label", label);
  }
  renderOverviewFocus();
}

function renderOverviewFocus() {
  const telemetry = el("telemetry-state").dataset.state;
  let focus = ["waiting", "Checking service status", "Waiting for the first telemetry snapshot.", "View telemetry", "#traffic-section", "pulse"];
  if (telemetry === "unavailable") {
    focus = ["warning", "Telemetry refresh needed", "The latest gateway snapshot could not be loaded.", "View telemetry", "#traffic-section", "refresh"];
  } else if (telemetry === "live" && overview) {
    const {release, health, slo} = overview;
    if (!health.some(item => item.revision === release.active && item.ready)) {
      focus = ["critical", "Active endpoint unavailable", release.active + " did not pass its latest readiness check.",
        "Inspect serving revisions", "#serving-revisions", "chip"];
    } else if (overviewIncidents > 0) {
      focus = ["critical", overviewIncidents === 1 ? "1 open incident" : overviewIncidents + " open incidents",
        "Review the incident timeline and acknowledgement state.", "Open incident center", "#incidents", "bell"];
    } else if (slo.sample_complete && (slo.success_target_met === false || slo.latency_target_met === false)) {
      focus = ["warning", "Service target missed", "Review recent request outcomes and gateway latency.",
        "Investigate traffic", "#traffic-section", "pulse"];
    } else if (overviewOpenGates > 0) {
      focus = ["warning", "Staging evidence needs review", overviewOpenGates === 1 ? "1 staging area is open." : overviewOpenGates + " staging areas are open.",
        "Review launch gates", "#readiness-pane-launch", "ledger"];
    } else if (overviewIncidents === null || overviewOpenGates === null) {
      focus = ["waiting", "Checking incidents and staging evidence",
        "The active endpoint is ready. Other checks are awaiting data.", "View incidents", "#incidents", "pulse"];
    } else {
      focus = ["clear", "No open incidents", "The active endpoint is ready.", "View incidents", "#incidents", "check"];
    }
  }
  const [state, title, detail, actionLabel, destination, iconName] = focus;
  const panel = el("overview-focus");
  panel.dataset.state = state;
  panel.querySelector(".icon").className = "icon " + iconName;
  for (const [id, value] of [["overview-focus-title", title], ["overview-focus-detail", detail], ["overview-focus-action", actionLabel]]) {
    if (el(id).textContent !== value) el(id).textContent = value;
  }
  el("overview-focus-link").href = destination;
}

async function request(path, options = {}) {
  const {allowRejected = false, credential = token, validatingSession = false, ...init} = options;
  const headers = new Headers(init.headers || {});
  headers.set("X-Operations-Console", "1");
  if (credential) headers.set("Authorization", "Bearer " + credential);
  const response = await fetch(new URL(path, base), { ...init, headers, cache: "no-store" });
  if (response.status === 401 && !validatingSession && (browserSession || (token && credential === token))) {
    lockConsole("expired");
    throw new Error("Operator access expired.");
  }
  const body = await response.json();
  if (!response.ok && !(allowRejected && response.status === 422 && body.validation)) {
    const category = body.error?.category || (typeof body.detail === "string" ? body.detail : "");
    const reason = category.replaceAll("_", " ");
    const error = new Error(response.status === 401 ? "Operator authorization is required." : reason || "Request failed (" + response.status + ").");
    error.status = response.status;
    throw error;
  }
  return body;
}

function downloadJson(data, filename) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type: "application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function cell(value) {
  const td = document.createElement("td");
  if (value instanceof Node) td.append(value);
  else td.textContent = value;
  return td;
}

function row(...values) {
  const tr = document.createElement("tr");
  tr.append(...values.map(cell));
  return tr;
}

function empty(target, columns, message) {
  const tr = row(message);
  tr.firstChild.colSpan = columns;
  target.replaceChildren(tr);
}

function action(label, callback, disabled = false) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = label;
  button.disabled = disabled;
  if (["Validate", "Promote", "Rollback"].includes(label)) button.dataset.permission = label === "Validate" ? "validate" : "promote";
  button.addEventListener("click", callback);
  return button;
}

function targetNote(passed, target) {
  return target + (passed === null ? " · Awaiting traffic" : passed ? " · Met in this window" : " · Missed in this window");
}

let trafficWindow;
let selectedTrafficBucket = 0;

function inspectTrafficBucket(index, moveFocus = false) {
  if (!trafficWindow) return;
  const {traffic, window_ends_at: end} = trafficWindow;
  selectedTrafficBucket = Math.max(0, Math.min(index, traffic.length - 1));
  const bucket = traffic[selectedTrafficBucket];
  const next = traffic[selectedTrafficBucket + 1]?.start || end;
  el("traffic-reading").hidden = false;
  el("traffic-bucket-label").textContent = clockText(bucket.start) + " – " + clockText(next);
  el("traffic-bucket-completed").textContent = bucket.completed;
  el("traffic-bucket-unsuccessful").textContent = bucket.unsuccessful;
  const buttons = [...el("traffic").children];
  for (const [position, button] of buttons.entries()) {
    const current = position === selectedTrafficBucket;
    button.tabIndex = current ? 0 : -1;
    button.setAttribute("aria-pressed", String(current));
    if (current && moveFocus) button.focus({preventScroll: true});
  }
}

el("traffic").addEventListener("keydown", event => {
  const keys = {ArrowLeft: selectedTrafficBucket - 1, ArrowRight: selectedTrafficBucket + 1,
    Home: 0, End: (trafficWindow?.traffic.length ?? 1) - 1};
  if (!Object.hasOwn(keys, event.key)) return;
  event.preventDefault();
  inspectTrafficBucket(keys[event.key], true);
});

function drawTraffic(data) {
  const chart = el("traffic");
  const hasFocus = chart.contains(document.activeElement);
  if (trafficWindow?.window_minutes !== data.window_minutes) selectedTrafficBucket = data.traffic.length - 1;
  trafficWindow = data;
  const emptyChart = el("traffic-empty");
  emptyChart.hidden = data.request_count !== 0;
  emptyChart.textContent = "No requests in this window";
  const peak = Math.max(1, ...data.traffic.map(bucket => bucket.completed + bucket.unsuccessful));
  const interval = Math.max(1, Math.ceil(peak / 2));
  const maximum = data.request_count === 0 ? 1 : interval * 2;
  chart.classList.toggle("traffic-no-requests", data.request_count === 0);
  el("traffic-scale").replaceChildren(...Array.from({length: 6}, (_, index) => maximum * (5 - index) / 5).map(amount => {
    const label = document.createElement("span");
    label.textContent = amount.toLocaleString([], {maximumFractionDigits: 1});
    return label;
  }));
  el("traffic-labels").replaceChildren(...[...data.traffic.filter((_, index) => index % 2 === 0).map(bucket => bucket.start), data.window_ends_at].map(value => {
    const label = document.createElement("span");
    label.textContent = clockText(value);
    return label;
  }));
  const fragments = data.traffic.map((bucket, index) => {
    const group = document.createElement("button");
    group.type = "button";
    group.className = "bucket";
    const label = clockText(bucket.start) + " · " + bucket.completed + " completed, " + bucket.unsuccessful + " unsuccessful";
    group.title = label;
    group.setAttribute("aria-label", label);
    group.addEventListener("click", () => inspectTrafficBucket(index, true));
    for (const [key, style] of [["unsuccessful", "failed"], ["completed", "completed"]]) {
      const bar = document.createElement("i");
      bar.className = style;
      bar.style.height = bucket[key] / maximum * 100 + "%";
      group.append(bar);
    }
    return group;
  });
  chart.replaceChildren(...fragments);
  inspectTrafficBucket(selectedTrafficBucket, hasFocus);
  chart.setAttribute("aria-label", data.completed_count + " completed and " + (data.request_count - data.completed_count) +
    " unsuccessful requests over " + data.window_minutes + " minutes");
  el("traffic-period").classList.toggle("sr-only", !data.retention_may_truncate_window);
  el("traffic-period").textContent = data.retention_may_truncate_window
    ? "Retention may truncate this window. Use a shorter interval for complete recent coverage."
    : "Authorized requests by time bucket";
}

function approvalPolicy(snapshot) {
  const policy = snapshot.approval_policy;
  if (!policy || !["persistent-evidence", "gateway-process"].includes(policy.scope) ||
      ["approval_present", "process_rebuild_required", "requires_revalidation", "candidate_routing_paused_by_owner"].some(key => typeof policy[key] !== "boolean") ||
      (policy.scope === "gateway-process" ? typeof policy.owner_matches !== "boolean" : policy.owner_matches !== null)) return null;
  return policy;
}

function showApprovalPolicy(snapshot) {
  const policy = approvalPolicy(snapshot);
  let state = "unavailable", summary = "Approval ownership unavailable", detail = "Wait for current gateway policy before starting a canary or promoting. Ownership is separate from quality and readiness.";
  if (policy?.scope === "persistent-evidence") {
    state = "limited"; summary = "Persistent evidence approval · restart limitation";
    detail = "Simultaneous revocation-persistence failures are not covered across gateway restarts or replicas. This mode does not provide process ownership. Evidence, TTL, readiness and quality gates still apply.";
  } else if (policy?.process_rebuild_required) {
    state = "held"; summary = "Gateway process rebuild required";
    detail = "This gateway inherited another process context. Rebuild it through its application factory before issuing a new validation. Stored state is preserved.";
  } else if (policy?.requires_revalidation) {
    state = "held"; summary = "Fresh validation required after gateway change";
    detail = "The stored approval belongs to another gateway instance. Candidate traffic is held by ownership. Stop any stored canary and obtain fresh validation after storage faults are resolved.";
  } else if (policy?.scope === "gateway-process") {
    state = "scoped"; summary = policy.approval_present ? "Current gateway owns the stored approval" : "Current-process policy · validation required";
    detail = "One active local gateway per release store. Fresh validation is required after reconstruction. Ownership alone does not pass evidence, TTL, readiness or quality gates.";
  }
  el("approval-policy-status").dataset.state = state;
  el("approval-policy-summary").textContent = summary;
  el("approval-policy-detail").textContent = detail;
}

function showCanary(snapshot) {
  const state = snapshot.release.canary;
  const approval = snapshot.release.approval;
  const policy = approvalPolicy(snapshot);
  const ownerHeld = !policy || policy.process_rebuild_required || policy.requires_revalidation;
  const {max_percent: maximum, evidence, expired} = snapshot.canary || {};
  el("canary-control").hidden = !maximum && !state;
  const field = el("canary-percent");
  const limit = maximum ? (state ? maximum : Math.min(maximum, 5)) : 1;
  field.max = limit;
  if (Number(field.value) > limit) field.value = limit;
  field.disabled = busy || !maximum || !approval || expired || ownerHeld;
  el("set-canary").textContent = state ? "Update split" : "Start canary";
  el("set-canary").disabled = field.disabled || !snapshot.health.find(item => item.revision === approval?.revision)?.ready;
  el("stop-canary").disabled = busy || !state;
  el("stop-canary").textContent = policy?.candidate_routing_paused_by_owner ? "Stop stored canary" : "Stop canary";
  el("canary-summary").textContent = state
    ? state.revision + " · " + (policy?.candidate_routing_paused_by_owner ? "Stored canary · traffic held by ownership"
      : !policy ? "Stored canary · ownership unavailable" : expired ? "Window expired" : state.percent + "% configured split")
    : approval ? (ownerHeld ? "Stored approval · fresh validation required · " : "Approved candidate · ") + approval.revision : "Validate a candidate to start a rollout.";
  el("canary-evidence").textContent = evidence
    ? evidence.samples + " / " + evidence.minimum_samples + " required samples · " +
      (evidence.success_percent === null ? "—" : evidence.success_percent.toFixed(1) + "% success") + " · " +
      (evidence.p95_ms === null ? "—" : evidence.p95_ms.toFixed(0) + " ms p95") + " · " +
      (evidence.passed ? "Gate passed" : evidence.degraded ? "Gate failed" : "Collecting evidence")
    : "";
}

function showOverview(snapshot) {
  const {release, telemetry: t, slo, health} = snapshot;
  showApprovalPolicy(snapshot);
  showCanary(snapshot);
  const activeReady = health.some(item => item.revision === release.active && item.ready);
  el("active").textContent = release.active;
  el("active").closest("article").classList.toggle("active-healthy", activeReady);
  el("active-note").textContent = activeReady ? "Endpoint ready" : "Endpoint unavailable";
  el("requests").textContent = t.request_count.toLocaleString();
  el("throughput").textContent = t.requests_per_second + " requests/sec";
  el("success").textContent = t.success_percent === null ? "—" : t.success_percent + "%";
  el("success-target").textContent = slo.sample_complete
    ? targetNote(slo.success_target_met, "Target " + slo.success_target_percent + "%")
    : "Incomplete observation window";
  el("duration").textContent = t.p95_gateway_duration_ms === null ? "—" : t.p95_gateway_duration_ms + " ms";
  el("latency-target").textContent = slo.sample_complete
    ? targetNote(slo.latency_target_met, "Target ≤ " + slo.p95_target_ms + " ms")
    : "Incomplete observation window";
  el("first-delta").hidden = t.p95_first_delta_ms === null;
  el("first-delta").textContent = "p95 first text · " + (t.p95_first_delta_ms === null ? "—" : t.p95_first_delta_ms + " ms");
  el("generation").textContent = "Generation " + release.generation;
  el("last-refresh").hidden = false;
  el("last-refresh").textContent = "Window ends " + dateText(t.window_ends_at);
  const readyCount = health.filter(item => item.ready).length;
  el("serving-caption").textContent = readyCount + " of " + health.length + " endpoints ready";
  el("revision-health").replaceChildren(...health.map(item => {
    const state = document.createElement("span");
    const active = item.revision === release.active;
    state.className = "revision-pill " + (item.ready ? "revision-ready" : "revision-unready");
    state.textContent = item.ready ? (active ? "Active" : "Ready") : (active ? "Active · unavailable" : "Unavailable");
    return row(item.revision, state);
  }));
  drawTraffic(t);
  el("outcomes").replaceChildren(...Object.entries(t.by_outcome).map(([name, count]) => {
    const item = document.createElement("span");
    item.textContent = name.replaceAll("_", " ") + " · " + count;
    return item;
  }));

  const select = el("benchmark-revision");
  const previousSelection = select.value;
  const benchTargets = health.filter(item => flags.demo || item.revision !== release.active);
  select.replaceChildren(...benchTargets.map(({revision}) => new Option(revision, revision)));
  if (benchTargets.some(item => item.revision === previousSelection)) select.value = previousSelection;
  else if (flags.demo && previousSelection === "" && benchTargets.some(item => item.revision === release.active)) select.value = release.active;
  el("run-benchmark").disabled = busy || !flags.synthetic_benchmarks || !benchTargets.length;

  const rows = health.map(item => {
    const actions = document.createElement("div");
    actions.className = "toolbar";
    const revision = item.revision;
    if (revision !== release.active) {
      const policy = approvalPolicy(snapshot);
      const ownerHeld = !policy || policy.process_rebuild_required || policy.requires_revalidation;
      actions.append(action("Validate", () => releaseAction("validate", revision), busy || !item.ready || !!release.canary || !policy || policy.process_rebuild_required));
      if (release.approval?.revision === revision) {
        const requiresCanary = snapshot.canary?.max_percent > 0;
        const readyToPromote = !requiresCanary || (release.canary?.revision === revision
          && !snapshot.canary.expired && snapshot.canary.evidence?.passed);
        actions.append(action("Promote", () => releaseAction("promote", revision), busy || !item.ready || !readyToPromote || ownerHeld));
      }
    }
    if (revision === release.previous) {
      actions.append(action("Rollback", () => releaseAction("rollback", revision), busy || !item.ready));
    }
    const route = revision === release.active ? "Active"
      : revision === release.canary?.revision && !snapshot.canary.expired
        ? (!approvalPolicy(snapshot) ? "Stored canary · ownership unavailable" : snapshot.approval_policy.candidate_routing_paused_by_owner ? "Stored canary · ownership held" : "Canary · " + release.canary.percent + "%")
      : revision === release.previous ? "Rollback target" : "Inactive";
    return row(revision, item.ready ? "Ready" : "Unavailable", route, actions);
  });
  el("revisions").replaceChildren(...rows);
}

function showReports(reports) {
  benchmarkReports = reports;
  const complete = reports.filter(report => report.outcome === "completed" && report.result);
  el("compare-reports").hidden = complete.length < 2;
  for (const [index, id] of ["benchmark-baseline", "benchmark-comparison"].entries()) {
    const select = el(id);
    const existing = select.value;
    select.replaceChildren(...complete.map(report => new Option(report.revision + " · " +
      dateText(report.finished_at) + " · " + report.id.slice(0, 6), report.id)));
    if (complete.some(report => report.id === existing)) select.value = existing;
    else if (complete[index]) select.value = complete[index].id;
  }
  const baseline = el("benchmark-baseline");
  const comparison = el("benchmark-comparison");
  if (complete.length > 1 && comparison.value === baseline.value) {
    comparison.value = complete.find(report => report.id !== baseline.value).id;
  }
  const target = el("reports");
  if (!reports.length) {
    empty(target, 6, "No benchmark reports yet.");
    return;
  }
  target.replaceChildren(...reports.map(report => {
    const metrics = report.result;
    const matches = metrics ? ["en", "ar"].map(lang => {
      const result = metrics.exact_match[lang];
      return lang.toUpperCase() + " " + result.matched + "/" + result.attempted;
    }).join(" · ") : "—";
    const download = action("Export JSON", async () => {
      try {
        const data = await request("internal/operations/benchmarks/" + report.id);
        downloadJson(data, "benchmark-" + report.id + ".json");
      } catch (error) {
        notice(error.message, true);
      }
    });
    const firstDelta = metrics?.p95_time_to_first_delta_ms;
    return row(report.revision, report.outcome + " · " + report.profile.requests + " calls / " +
      report.profile.concurrency + " concurrent", firstDelta == null ? "—" : firstDelta + " ms",
      metrics?.successful_requests_per_second ?? "—", matches, download);
  }));
}

async function loadAudit() {
  const cursor = auditCursors.at(-1);
  const {events} = await request("internal/releases/history?after=" + cursor + "&limit=11");
  const visible = events.slice(0, 10);
  el("audit-prev").disabled = auditCursors.length === 1;
  el("audit-next").disabled = events.length <= 10;
  el("audit-next").dataset.cursor = visible.at(-1)?.generation || "";
  if (!visible.length) {
    empty(el("audit-events"), 5, "No release events yet.");
    return;
  }
  el("audit-events").replaceChildren(...visible.map(event => {
    const scores = event.detail.scores;
    const evidence = event.action === "validate"
      ? (event.detail.passed ? "Approved" : "Blocked") + (scores ? " · EN " + scores.en.matched + "/" + scores.en.attempted +
        " · AR " + scores.ar.matched + "/" + scores.ar.attempted : "")
      : event.action === "canary_set" ? event.detail.percent + "% candidate traffic"
      : event.action === "canary_stop" ? event.detail.reason.replaceAll("_", " ")
      : "Previous route " + event.detail.from;
    return row(dateText(event.event_time * 1000), event.action, event.revision, event.actor, evidence);
  }));
}

function qualityCell(score, minimum) {
  if (!score) return "Unavailable";
  const fragment = document.createDocumentFragment();
  const count = document.createElement("strong");
  count.textContent = score.matched + "/" + score.attempted;
  const floor = score.minimum_exact_match ?? minimum;
  const passed = score.accuracy_threshold_met ?? (floor == null ? null : score.matched >= Number(floor) * score.attempted);
  const complete = score.completed === score.attempted;
  const meta = document.createElement("small");
  meta.className = "muted";
  meta.textContent = floor == null ? "No minimum set" : "Minimum " + (Number(floor) * 100).toLocaleString(undefined, {maximumFractionDigits: 4}) + "%";
  const status = badge(!complete || passed === false ? "failed" : passed ? "passed" : "pending");
  if (!complete) status.textContent = "Incomplete";
  else if (passed === null) status.textContent = "Measured";
  fragment.append(count, status, meta);
  return fragment;
}

function qualityScoreChange(before, after) {
  if (!before || !after) return {status: "unavailable"};
  if (!before.attempted || before.attempted !== after.attempted ||
      before.completed !== before.attempted || after.completed !== after.attempted) return {status: "incomparable"};
  return {
    status: "comparable", attempted: after.attempted,
    baseline_matched: before.matched, selected_matched: after.matched,
    exact_match_delta_pp: 100 * (after.matched - before.matched) / after.attempted,
  };
}

function qualityChange(score) {
  if (score.status !== "comparable") return score.status === "unavailable" ? "Score unavailable" : "Incomparable scores";
  const result = document.createDocumentFragment();
  const scores = document.createElement("strong");
  scores.textContent = score.baseline_matched + "/" + score.attempted + " → " + score.selected_matched + "/" + score.attempted;
  const delta = document.createElement("small");
  delta.className = "quality-delta";
  const change = score.exact_match_delta_pp;
  delta.dataset.direction = change > 0 ? "up" : change < 0 ? "down" : "flat";
  delta.textContent = change ? new Intl.NumberFormat(undefined, {signDisplay: "always", maximumFractionDigits: 1})
    .format(change) + " percentage points" : "No change";
  result.append(scores, delta);
  return result;
}

function qualityCaseChanges(before, after, overall) {
  if (overall.en.status !== "comparable" || overall.ar.status !== "comparable" ||
      !Array.isArray(before.failed_cases) || !Array.isArray(after.failed_cases)) return null;
  const previous = new Set(before.failed_cases);
  const current = new Set(after.failed_cases);
  return {
    new_failures: [...current].filter(id => !previous.has(id)).sort(),
    recovered_cases: [...previous].filter(id => !current.has(id)).sort(),
    persistent_failures: [...current].filter(id => previous.has(id)).sort(),
  };
}

function renderQualityCaseChanges(casesByStatus) {
  const container = el("quality-case-comparison-groups");
  const note = el("quality-case-comparison-note");
  container.replaceChildren();
  if (!casesByStatus) {
    note.textContent = "Case changes require complete results and recorded failure lists for both validations.";
    return;
  }
  const changes = [
    ["New failures", casesByStatus.new_failures, "new"],
    ["Recovered cases", casesByStatus.recovered_cases, "recovered"],
    ["Persistent failures", casesByStatus.persistent_failures, "persistent"],
  ];
  const hasFailures = changes.some(([, cases]) => cases.length);
  note.textContent = hasFailures ? "" : "Both validations passed every case.";
  if (!hasFailures) return;
  container.append(...changes.map(([label, cases, state]) => {
    const group = document.createElement("details");
    group.dataset.state = state;
    const heading = document.createElement("summary");
    heading.textContent = label + " · " + cases.length;
    group.append(heading);
    const entries = document.createElement("ul");
    for (const id of cases) {
      const item = document.createElement("li");
      item.textContent = id;
      entries.append(item);
    }
    if (!cases.length) {
      const item = document.createElement("li");
      item.textContent = "None";
      entries.append(item);
    }
    group.append(entries);
    group.open = Boolean(cases.length);
    return group;
  }));
}

function renderQualityComparison() {
  qualityComparison = null;
  el("export-quality-comparison").disabled = true;
  const current = qualityEvents.find(event => event.generation === qualitySelection);
  const digest = current?.detail.dataset_sha256;
  const select = el("quality-baseline");
  const previous = select.value;
  const candidates = digest && current.detail.scores ? qualityEvents.filter(event =>
    event.generation < current.generation && event.detail.dataset_sha256 === digest && event.detail.scores) : [];
  select.replaceChildren(new Option("Select an earlier validation", ""), ...candidates.map(event =>
    new Option(event.revision + " · generation " + event.generation, String(event.generation))));
  const baseline = candidates.find(event => String(event.generation) === previous);
  select.disabled = !candidates.length;
  select.value = baseline ? previous : "";
  el("quality-comparison-result").hidden = !baseline;
  const note = el("quality-comparison-note");
  if (!baseline) {
    note.textContent = candidates.length ? "Available baselines use the same dataset checksum."
      : "No earlier scored validation with the same dataset checksum in this history.";
    return;
  }
  const before = baseline.detail;
  const after = current.detail;
  note.textContent = "Baseline → selected validation. " + (before.policy && after.policy && before.policy !== after.policy
    ? "Recorded release policies differ." : "Changes are in exact-match rate.");
  const oldTasks = before.scores_by_category || {};
  const newTasks = after.scores_by_category || {};
  const tasks = [...new Set([...Object.keys(oldTasks), ...Object.keys(newTasks)])].sort();
  const scores = Object.fromEntries([["overall", before.scores, after.scores], ...tasks.map(task =>
    [task, oldTasks[task], newTasks[task]])].map(([name, left, right]) =>
    [name, {en: qualityScoreChange(left?.en, right?.en), ar: qualityScoreChange(left?.ar, right?.ar)}]));
  const changes = qualityCaseChanges(before, after, scores.overall);
  el("quality-comparison-scores").replaceChildren(...Object.entries(scores).map(([name, values]) =>
    row(name[0].toUpperCase() + name.slice(1), qualityChange(values.en), qualityChange(values.ar))));
  renderQualityCaseChanges(changes);
  const recordedDecision = event => ({
    revision: event.revision, generation: event.generation, passed: event.detail.passed,
    recorded_at: new Date(event.event_time * 1000).toISOString(), policy_fingerprint: event.detail.policy || null,
  });
  qualityComparison = {
    schema_version: 1, dataset: after.dataset, dataset_sha256: digest,
    baseline: recordedDecision(baseline), selected: recordedDecision(current),
    scores, case_changes: changes,
  };
  el("export-quality-comparison").disabled = false;
}

function renderQuality() {
  const filter = el("quality-filter").value;
  const visible = qualityEvents.filter(event => filter === "all" || (event.detail.passed ? "approved" : "blocked") === filter);
  const event = visible.find(item => item.generation === qualitySelection) || visible[0];
  qualitySelection = event?.generation ?? null;
  el("quality-status").textContent = visible.length ? visible.length + (visible.length === 1 ? " decision shown" : " decisions shown")
    : qualityEvents.length ? "No decisions match this filter." : "No validations recorded. Validate a candidate in Release control.";
  el("quality-history").replaceChildren(...visible.map(item => {
    const listItem = document.createElement("li");
    const button = action(item.revision, () => {
      qualitySelection = item.generation;
      renderQuality();
      el("quality-history").querySelector('[aria-pressed="true"]')?.focus();
    });
    button.setAttribute("aria-pressed", String(item === event));
    const time = document.createElement("small");
    time.textContent = dateText(item.event_time * 1000);
    const decision = badge(item.detail.passed ? "passed" : "failed");
    decision.textContent = item.detail.passed ? "Approved" : "Blocked";
    button.append(decision, time);
    listItem.append(button);
    return listItem;
  }));
  el("export-quality").disabled = !event;
  el("quality-evidence").hidden = !event;
  el("quality-detail-title").textContent = event ? event.revision + (event.detail.passed ? " approved" : " blocked") : "Decision evidence";
  el("quality-meta").textContent = event ? "Generation " + event.generation + " · " + (event.detail.dataset || "Dataset unavailable")
    : "Select a validation from the history.";
  if (!event) {
    renderQualityComparison();
    return;
  }
  const detail = event.detail;
  const checks = [["Overall", detail.scores, detail.minimum_by_language || {}]];
  for (const [category, scores] of Object.entries(detail.scores_by_category || {})) {
    checks.push([category[0].toUpperCase() + category.slice(1), scores, {}]);
  }
  el("quality-scores").replaceChildren(...checks.map(([name, scores, thresholds]) =>
    row(name, qualityCell(scores?.en, thresholds.en), qualityCell(scores?.ar, thresholds.ar))));
  const failures = detail.failed_cases || [];
  el("quality-case-note").textContent = detail.reason ? String(detail.reason).replaceAll("_", " ")
    : failures.length ? failures.length + (failures.length === 1 ? " case" : " cases") + " below the exact-match requirement"
    : "No failed cases recorded.";
  el("quality-cases").replaceChildren(...failures.map(id => {
    const item = document.createElement("li");
    item.textContent = id;
    return item;
  }));
  el("quality-checksum").textContent = detail.dataset_sha256 || "Unavailable";
  renderQualityComparison();
}

async function loadQuality() {
  if (loadingQuality || el("operator-console").hidden) return;
  loadingQuality = true;
  el("refresh-quality").disabled = true;
  el("quality-status").textContent = "Loading validation decisions…";
  try {
    const result = await request("internal/releases/quality");
    if (el("operator-console").hidden) return;
    qualityEvents = result.events;
    renderQuality();
  } catch (error) {
    el("quality-status").textContent = error.message + " Retry using Refresh validation history.";
  } finally {
    loadingQuality = false;
    el("refresh-quality").disabled = false;
  }
}

el("refresh-quality").addEventListener("click", loadQuality);
el("quality-filter").addEventListener("change", renderQuality);
el("quality-baseline").addEventListener("change", renderQualityComparison);
el("export-quality-comparison").addEventListener("click", () => {
  if (!qualityComparison) return;
  const {baseline, selected} = qualityComparison;
  downloadJson(qualityComparison, "release-quality-comparison-" + baseline.generation + "-to-" + selected.generation + ".json");
});
el("export-quality").addEventListener("click", () => {
  const event = qualityEvents.find(item => item.generation === qualitySelection);
  if (event) downloadJson(event, "release-quality-" + event.generation + ".json");
});

async function loadReleaseActivity(generation) {
  const {events} = await request("internal/releases/history?after=" + Math.max(0, generation - 4) + "&limit=4");
  const timeline = el("recent-release-events");
  if (!events.length) {
    const emptyEvent = document.createElement("li");
    emptyEvent.className = "muted";
    emptyEvent.textContent = "No release events yet. Validate a candidate to begin.";
    timeline.replaceChildren(emptyEvent);
    return;
  }
  timeline.replaceChildren(...events.reverse().map(event => {
    const rejected = event.action === "validate" && !event.detail.passed;
    const arabicScore = event.detail.scores?.ar;
    const failuresInArabic = arabicScore && arabicScore.matched < arabicScore.attempted;
    const blockedLabel = failuresInArabic ? "Arabic regression blocked" : "Candidate blocked";
    const validation = rejected ? [blockedLabel, "bell", "pending"] : ["Candidate validated", "check", "passed"];
    const [title, icon, state] = ({
      validate: validation,
      validate_start: ["Prior approval cleared", "refresh", "pending"],
      promote: ["Candidate promoted", "layers", "passed"],
      rollback: ["Revision restored", "refresh", "passed"],
      canary_set: ["Canary traffic updated", "pulse", "attested"],
      canary_stop: ["Canary stopped", "pulse", "attested"],
    })[event.action] || ["Release event recorded", "ledger", "attested"];
    const item = document.createElement("li");
    const mark = document.createElement("span");
    mark.className = "timeline-icon " + state;
    mark.setAttribute("aria-hidden", "true");
    const glyph = document.createElement("i");
    glyph.className = "icon " + icon;
    mark.append(glyph);
    const label = document.createElement("span");
    const heading = document.createElement("strong");
    heading.textContent = title;
    const detail = document.createElement("small");
    detail.className = "muted";
    detail.textContent = event.revision + " · " + dateText(event.event_time * 1000);
    label.append(heading, detail);
    const result = badge(state);
    result.textContent = rejected ? "Blocked" : state === "passed" ? "Completed" : "Recorded";
    item.append(mark, label, result);
    return item;
  }));
}

async function refresh() {
  if (refreshing || el("operator-console").hidden || (!flags.demo && !token && !browserSession)) return;
  refreshing = true;
  const minutes = el("window").value;
  el("refresh").disabled = true;
  el("window").disabled = true;
  try {
    if (!overview) showTelemetryState("waiting", "Loading telemetry");
    await loadDashboardControls();
    await loadDevelopmentPlan();
    const snapshot = await request("internal/operations/overview?minutes=" + minutes);
    showOverview(snapshot);
    overview = snapshot;
    showTelemetryState("live", "Telemetry current");
    el("export-handover").disabled = false;
    const sections = await Promise.allSettled([
      request("internal/operations/benchmarks").then(payload => showReports(payload.reports)),
      loadAudit(), loadReleaseActivity(snapshot.release.generation), loadIncidents(), loadRequests(), loadReadiness(), loadWorkloads(), loadDocumentReviews(),
    ]);
    const failed = sections.find(result => result.status === "rejected");
    if (failed) {
      refreshError = "Some views could not refresh. " + failed.reason.message;
      notice(refreshError, true);
    } else {
      if (el("message").textContent === refreshError) notice("");
      refreshError = "";
    }
  } catch (error) {
    const status = error.status === 401 ? "Operator access required"
      : overview ? "Telemetry refresh delayed" : "Telemetry unavailable";
    showTelemetryState("unavailable", status);
    refreshError = error.message;
    notice(refreshError, true);
  } finally {
    refreshing = false;
    el("refresh").disabled = false;
    el("window").disabled = false;
    el("dashboard-model").disabled = !dashboardControls || dashboardControls.models.length < 2 || busy;
  }
}

async function busyAction(callback) {
  if (busy) return;
  busy = true;
  notice("");
  if (overview) showOverview(overview);
  try {
    await callback();
  } catch (error) {
    notice(error.message, true);
  } finally {
    busy = false;
    await refresh();
  }
}

function reviewRoute(title, detail, apply) {
  const dialog = el("route-review");
  if (busy || dialog.open) return;
  pendingRoute = apply;
  el("route-review-title").textContent = title;
  el("route-review-detail").textContent = detail;
  el("confirm-route").textContent = title;
  dialog.showModal();
}

el("route-review").addEventListener("cancel", () => { pendingRoute = undefined; });
el("cancel-route").addEventListener("click", () => {
  pendingRoute = undefined;
  el("route-review").close();
});
el("confirm-route").addEventListener("click", () => {
  const apply = pendingRoute;
  if (!apply) return;
  pendingRoute = undefined;
  el("route-review").close();
  apply();
});

function releaseAction(verb, revision) {
  const {active, generation} = overview.release;
  if (verb === "validate") return commitRelease(verb, revision, generation);
  const label = verb === "promote" ? "Promote" : "Roll back";
  reviewRoute(label + " " + revision, "New requests will switch from " + active + " to " + revision +
    ". This change applies only if generation " + generation + " is still current.",
    () => commitRelease(verb, revision, generation));
}

function commitRelease(verb, revision, generation) {
  return busyAction(async () => {
    const data = await request("internal/releases/" + verb, {
      method: "POST", allowRejected: true,
      headers: {"Content-Type": "application/json", "X-Release-Generation": String(generation)},
      body: JSON.stringify({revision}),
    });
    const check = data.validation;
    const counts = check?.scores;
    const details = counts ? " · EN " + counts.en.matched + "/" + counts.en.attempted +
      " · AR " + counts.ar.matched + "/" + counts.ar.attempted : "";
    el("release-result").textContent = check
      ? revision + (check.passed ? " approved" : " blocked") + details
      : "Active revision · " + data.active;
  });
}

el("set-canary").addEventListener("click", () => {
  const field = el("canary-percent");
  if (!field.reportValidity() || !field.value || !overview.release.approval) return;
  const percent = field.valueAsNumber;
  const {active, approval, generation} = overview.release;
  reviewRoute("Apply " + percent + "% canary", percent + "% of eligible requests will route to " + approval.revision +
    ". Remaining requests will stay on " + active + ".", () => busyAction(async () => {
    await request("internal/releases/canary", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Release-Generation": String(generation)},
      body: JSON.stringify({revision: overview.release.approval.revision, percent}),
    });
    el("release-result").textContent = "Canary traffic updated.";
  }));
});

el("stop-canary").addEventListener("click", () => {
  const {active, canary, generation} = overview.release;
  const candidate = canary?.revision;
  if (!candidate) return;
  reviewRoute("Stop canary", "New requests will stop routing to " + candidate + " and return to " + active + ".",
    () => busyAction(async () => {
      await request("internal/releases/canary", {method: "DELETE", headers: {"X-Release-Generation": String(generation)}});
      el("release-result").textContent = "Canary stopped. New requests go to the active revision.";
    }));
});

function togglePassword(input, button, label, reveal = false) {
  if (!input || !button) return;
  input.type = reveal ? "text" : "password";
  button.setAttribute("aria-label", (reveal ? "Hide " : "Show ") + label);
  button.classList.toggle("revealed", reveal);
}

function setConsoleVisible(visible) {
  el("operator-console").hidden = !visible;
  document.body.classList.toggle("operator-active", visible);
  el("sign-in").hidden = visible;
  document.title = visible ? "GPU Operations | Private inference platform" : "GPU Operations | Sign in";
}

function lockConsole(reason) {
  browserSession = false;
  token = "";
  const operatorInput = el("operator-token");
  if (operatorInput) operatorInput.value = "";
  togglePassword(operatorInput, el("toggle-token"), "token");
  for (const dialog of document.querySelectorAll("dialog[open]")) dialog.close();
  setConsoleVisible(false);
  const returnTo = new URL(location.href);
  returnTo.searchParams.set("access", reason);
  history.replaceState(null, "", returnTo);
  location.reload();
}

function openConsole() {
  if (!(flags.demo === true ? demoSignedIn : token || browserSession)) return;
  setConsoleVisible(true);
  const destination = new URL(location.href);
  destination.searchParams.delete("access");
  if (!destination.hash || destination.hash === "#sign-in") destination.hash = "#overview";
  history.replaceState(null, "", destination);
  showWorkspace(true);
  const heading = document.getElementById(activeView)?.querySelector("h1, h2");
  if (heading) {
    heading.tabIndex = -1;
    heading.focus({preventScroll: true});
  }
  refresh();
}

function mountOperatorForm() {
  if (el("operator-sign-in")) return;
  const template = el("operator-sign-in-template");
  template.after(template.content.cloneNode(true));
  const form = el("operator-sign-in");
  const operatorInput = el("operator-token");
  const tokenVisibility = el("toggle-token");
  el("access-help").addEventListener("click", () => el("access-support-dialog").showModal());

  tokenVisibility.addEventListener("click", () =>
    togglePassword(operatorInput, tokenVisibility, "token", operatorInput.type === "password"));

  form.addEventListener("submit", async event => {
    event.preventDefault();
    const button = el("connect");
    if (button.disabled || flags.demo) return;
    const credential = operatorInput.value.trim();
    const feedback = el("access-feedback");
    if (!credential) {
      feedback.textContent = "Enter your workspace access token.";
      operatorInput.focus();
      return;
    }
    button.disabled = true;
    feedback.textContent = "Checking operator access…";
    try {
      const session = await request("internal/operations/session", {credential, validatingSession: true});
      setDashboardPermissions(session.permissions);
      token = credential;
      operatorInput.value = "";
      togglePassword(operatorInput, tokenVisibility, "token");
      feedback.textContent = "";
      openConsole();
    } catch (error) {
      operatorInput.value = "";
      togglePassword(operatorInput, tokenVisibility, "token");
      feedback.textContent = error.status === 401 ? "This token could not sign in. Check the token and workspace permissions."
        : "The sign-in service could not verify your token. Try again.";
      operatorInput.focus();
    } finally {
      button.disabled = false;
    }
  });
}

function mountDemoForm() {
  if (el("demo-sign-in")) return;
  const template = el("demo-sign-in-template");
  template.after(template.content.cloneNode(true));
  const {username, password} = flags.demo_credentials;
  el("demo-credentials").textContent = "Username " + username + " · Password " + password;
  const demoPassword = el("demo-password");
  const demoToggle = el("toggle-demo-password");
  const form = el("demo-sign-in");
  const feedback = el("access-feedback");
  const clearError = () => {
    demoPassword.removeAttribute("aria-invalid");
    feedback.classList.remove("access-error");
    feedback.textContent = "";
  };
  form.addEventListener("input", clearError);
  demoToggle.addEventListener("click", () =>
    togglePassword(demoPassword, demoToggle, "password", demoPassword.type === "password"));

  el("fill-demo").addEventListener("click", () => {
    if (!flags.demo_credentials) return;
    clearError();
    el("demo-username").value = flags.demo_credentials.username;
    demoPassword.value = flags.demo_credentials.password;
    togglePassword(demoPassword, demoToggle, "password");
    el("open-demo").focus();
  });

  form.addEventListener("submit", async event => {
    event.preventDefault();
    const button = el("open-demo");
    if (!flags.demo || button.disabled) return;
    clearError();
    button.disabled = true;
    form.setAttribute("aria-busy", "true");
    button.textContent = "Signing in…";
    feedback.textContent = "Checking demo credentials…";
    try {
      await request("internal/operations/demo/sign-in", {
        method: "POST", validatingSession: true, headers: {"Content-Type": "application/json"},
        body: JSON.stringify({username: el("demo-username").value.trim(), password: demoPassword.value}),
      });
      demoSignedIn = true;
      const session = await request("internal/operations/session", {validatingSession: true});
      setDashboardPermissions(session.permissions);
      event.target.reset();
      togglePassword(demoPassword, demoToggle, "password");
      feedback.textContent = "";
      openConsole();
    } catch (error) {
      demoPassword.value = "";
      togglePassword(demoPassword, demoToggle, "password");
      const rejected = error.status === 401 || error.status === 400;
      if (rejected) demoPassword.setAttribute("aria-invalid", "true");
      feedback.classList.add("access-error");
      feedback.textContent = rejected
        ? "Incorrect demo username or password. Use the sample credentials above."
        : "The demo sign-in service is unavailable. Try again.";
      demoPassword.focus();
    } finally {
      form.removeAttribute("aria-busy");
      button.textContent = "Sign in";
      button.disabled = false;
    }
  });
}

const workspaceMenu = el("account-menu");
el("access-support").addEventListener("click", () => el("access-support-dialog").showModal());
el("workspace-refresh").addEventListener("click", () => {
  workspaceMenu.open = false;
  refresh();
});
document.addEventListener("click", event => {
  if (workspaceMenu.open && !workspaceMenu.contains(event.target)) workspaceMenu.open = false;
});
workspaceMenu.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    workspaceMenu.open = false;
    workspaceMenu.querySelector("summary").focus();
  }
});
el("organization-sign-in").addEventListener("click", () => {
  if (!flags.browser_sso) return;
  const destination = new URL("operations/identity/sign-in", base);
  destination.searchParams.set("view", activeView || "overview");
  location.assign(destination);
});
el("sign-out").addEventListener("click", async () => {
  workspaceMenu.open = false;
  if (flags.demo) {
    demoSignedIn = false;
    location.hash = "#sign-in";
  } else if (browserSession) {
    try {
      await request("operations/identity/sign-out", {method: "POST"});
      lockConsole("signed-out");
    } catch (error) {
      notice(error.message, true);
    }
  } else {
    lockConsole("signed-out");
  }
});
el("retry-access").addEventListener("click", initialize);

el("refresh").addEventListener("click", refresh);
el("export-handover").addEventListener("click", async () => {
  const button = el("export-handover");
  button.disabled = true;
  try {
    const snapshot = await request("internal/operations/handover?minutes=" + el("window").value);
    downloadJson(snapshot, "gpu-operations-handover.json");
    notice("Handover snapshot exported.");
  } catch (error) {
    notice(error.message, true);
  } finally {
    button.disabled = false;
  }
});
el("window").addEventListener("change", refresh);
el("audit-prev").addEventListener("click", () => { if (auditCursors.length > 1) auditCursors.pop(); loadAudit().catch(error => notice(error.message, true)); });
el("audit-next").addEventListener("click", () => { if (el("audit-next").dataset.cursor) auditCursors.push(el("audit-next").dataset.cursor); loadAudit().catch(error => notice(error.message, true)); });

el("compare-benchmarks").addEventListener("click", () => {
  const first = benchmarkReports.find(report => report.id === el("benchmark-baseline").value);
  const second = benchmarkReports.find(report => report.id === el("benchmark-comparison").value);
  const target = el("comparison-result");
  if (!first || !second || first.id === second.id) {
    target.textContent = "Choose two different completed reports.";
    return;
  }
  if (first.environment !== second.environment || first.profile.requests !== second.profile.requests ||
      first.profile.concurrency !== second.profile.concurrency || first.profile.warmup !== second.profile.warmup ||
      first.result.workload !== second.result.workload) {
    target.textContent = "Choose reports with the same environment, workload, and load settings.";
    return;
  }
  const a = first.result;
  const b = second.result;
  const count = (item) => item.exact_match.en.matched + item.exact_match.ar.matched;
  target.textContent = first.revision + " → " + second.revision + " · p95 first text " +
    a.p95_time_to_first_delta_ms + " → " + b.p95_time_to_first_delta_ms +
    " ms · throughput " + a.successful_requests_per_second + " → " +
    b.successful_requests_per_second + " req/s · exact answers " + count(a) + " → " + count(b);
});

el("run-benchmark").addEventListener("click", () => busyAction(async () => {
  const revision = encodeURIComponent(el("benchmark-revision").value);
  const concurrency = el("benchmark-concurrency").value;
  notice("Benchmark running on " + el("benchmark-revision").value + "…");
  const report = await request("internal/operations/benchmarks/" + revision + "?requests=8&concurrency=" + concurrency, {method: "POST"});
  notice("Saved benchmark " + report.id.slice(0, 8) + " · " + report.outcome);
}));

for (const language of ["en", "ar"]) {
  el("probe-" + language).addEventListener("click", () => busyAction(async () => {
    const result = await request("internal/operations/demo/probe/" + language, {method: "POST"});
    el("probe-result").textContent = result.answer + (result.exact ? " · Exact match · " : " · Mismatch · ") + result.revision;
  }));
}

function showIncidents(data) {
  const count = data.open_count;
  const status = count === 0 ? "No open incidents" : count + (count === 1 ? " open incident" : " open incidents");
  el("incident-open-count").textContent = status;
  overviewIncidents = count;
  renderOverviewFocus();
  if (incidentSnapshot && JSON.stringify(incidentSnapshot.incidents) === JSON.stringify(data.incidents)) return;
  incidentSnapshot = data;
  renderIncidentQueue();
}

function incidentStatus(incident) {
  return incident.resolved_at ? "Resolved" : incident.acknowledged_at ? "Acknowledged" : "Needs acknowledgement";
}

function incidentBadge(element, incident) {
  element.dataset.state = incident.resolved_at ? "resolved" : incident.acknowledged_at ? "acknowledged" : incident.severity;
  element.textContent = incidentStatus(incident);
}

function renderIncidentQueue() {
  const incidents = incidentSnapshot?.incidents || [];
  const filter = el("incident-filter").value;
  const query = el("incident-search").value.trim().toLowerCase();
  const visible = incidents.filter(incident => {
    const matchesStatus = filter === "all" || (filter === "open" && !incident.resolved_at)
      || (filter === "unacknowledged" && !incident.resolved_at && !incident.acknowledged_at)
      || (filter === "resolved" && Boolean(incident.resolved_at));
    return matchesStatus && (incident.summary + " " + incident.signal.replaceAll("_", " ")).toLowerCase().includes(query);
  });
  const selected = visible.find(incident => incident.id === incidentSelection) || visible[0];
  incidentSelection = selected?.id ?? null;
  const status = el("incident-results");
  status.textContent = !incidentSnapshot ? "Incident history unavailable. Refresh the workspace to retry."
    : !incidents.length ? "No incident history yet."
    : !visible.length ? "No incidents match your filters."
    : "Showing " + visible.length + " of " + incidents.length + " recent incidents.";
  const list = el("incident-list");
  const focused = list.contains(document.activeElement) ? document.activeElement.dataset.incidentId : null;
  list.replaceChildren(...visible.map(incident => {
    const item = document.createElement("li");
    const button = action("", () => {
      incidentSelection = incident.id;
      el("incident-action-status").textContent = "";
      for (const option of list.querySelectorAll("button")) {
        option.setAttribute("aria-pressed", String(option === button));
      }
      renderIncidentDetail(incident);
      if (window.matchMedia("(max-width: 760px)").matches) el("incident-detail-title").focus();
    });
    button.dataset.incidentId = incident.id;
    button.setAttribute("aria-pressed", String(incident === selected));
    const title = document.createElement("strong");
    title.textContent = incident.summary;
    const state = document.createElement("span");
    state.className = "incident-state";
    incidentBadge(state, incident);
    const opened = document.createElement("small");
    opened.textContent = dateText(incident.opened_at);
    button.append(title, state, opened);
    item.append(button);
    return item;
  }));
  if (focused) {
    ([...list.querySelectorAll("button")].find(button => button.dataset.incidentId === focused)
      || list.querySelector("button") || el("incident-filter")).focus({preventScroll: true});
  }
  renderIncidentDetail(selected);
}

function renderIncidentDetail(incident) {
  el("incident-detail-title").textContent = incident?.summary || "Incident details";
  el("incident-detail-copy").textContent = incident?.detail || "Select an incident to inspect its recorded timeline.";
  el("incident-detail-state").hidden = !incident;
  el("incident-detail-content").hidden = !incident;
  if (!incident) return;
  incidentBadge(el("incident-detail-state"), incident);
  const entries = [
    ["Severity", incident.severity === "critical" ? "Critical" : "Warning"],
    ["Signal", incident.signal.replaceAll("_", " ")],
    ["Opened", dateText(incident.opened_at)],
    ["Acknowledged", incident.acknowledged_at
      ? dateText(incident.acknowledged_at) + (incident.acknowledged_by ? " · " + incident.acknowledged_by : "") : "—"],
    ["Resolved", incident.resolved_at ? dateText(incident.resolved_at) : "—"],
  ];
  el("incident-detail-timeline").replaceChildren(...entries.flatMap(([label, value]) => {
    const term = document.createElement("dt");
    term.textContent = label;
    const detail = document.createElement("dd");
    detail.textContent = value;
    return [term, detail];
  }));
  el("acknowledge-incident").hidden = Boolean(incident.resolved_at || incident.acknowledged_at);
}

for (const [id, eventName] of [["incident-filter", "change"], ["incident-search", "input"]]) {
  el(id).addEventListener(eventName, () => {
    el("incident-action-status").textContent = "";
    renderIncidentQueue();
  });
}
el("acknowledge-incident").addEventListener("click", () => {
  const incident = incidentSnapshot?.incidents.find(item => item.id === incidentSelection);
  if (!incident || incident.resolved_at || incident.acknowledged_at) return;
  busyAction(async () => {
    await request("internal/operations/incidents/" + incident.id + "/acknowledge", {method: "POST"});
    await loadIncidents();
    el("incident-action-status").textContent = "Acknowledged " + incident.summary + ".";
    (el("incident-list").querySelector('[aria-pressed="true"]') || el("incident-filter")).focus();
  });
});

async function loadIncidents() {
  try {
    const data = await request("internal/operations/incidents");
    showIncidents(data);
    return data;
  } catch (error) {
    overviewIncidents = null;
    incidentSnapshot = null;
    renderIncidentQueue();
    renderOverviewFocus();
    throw error;
  }
}

function showRequestDetail(sample) {
  if (selectedRequest !== (sample?.request_id || null)) el("request-copy-status").textContent = "";
  selectedRequest = sample?.request_id || null;
  el("request-trace").hidden = !sample;
  el("request-detail-empty").hidden = !!sample;
  const details = el("request-details");
  for (const button of el("recent-requests").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.requestId === selectedRequest));
  }
  if (!sample) {
    details.replaceChildren();
    el("request-trace-id").value = "";
    return;
  }
  el("request-trace-id").value = sample.request_id;
  const pairs = [
    ["Outcome", sample.outcome.replaceAll("_", " ")], ["Captured", dateText(sample.captured_at)],
    ["Serving revision", sample.revision || "Unassigned"], ["Workload", sample.workload || "Unassigned"], ["Response mode", sample.streaming ? "Streaming" : "JSON"],
    ["Gateway duration", sample.duration_ms + " ms"],
    ["First backend text", sample.first_delta_ms === null ? "—" : sample.first_delta_ms + " ms"],
  ];
  details.replaceChildren(...pairs.flatMap(([name, value]) => {
    const term = document.createElement("dt");
    const definition = document.createElement("dd");
    term.textContent = name;
    definition.textContent = value;
    return [term, definition];
  }));
}

let activeRequestId = "";
let requestLoadGeneration = 0;
let displayedRequests = null;
async function loadRequests() {
  const generation = ++requestLoadGeneration;
  const params = new URLSearchParams({minutes: el("window").value});
  const outcome = el("request-outcome").value;
  if (outcome) params.set("outcome", outcome);
  if (activeRequestId) params.set("request_id", activeRequestId);
  let data;
  try {
    data = await request("internal/operations/requests?" + params.toString());
  } catch (error) {
    if (generation !== requestLoadGeneration) return;
    el("request-results-status").textContent = "Request results could not refresh.";
    throw error;
  }
  if (generation !== requestLoadGeneration) return;
  const status = el("request-results-status");
  status.textContent = data.requests.length ? `Showing ${data.requests.length} in the last ${params.get("minutes")} minutes.`
    : "No requests match the selected filters.";
  const signature = params.toString() + JSON.stringify(data.requests);
  if (signature === displayedRequests) return;
  displayedRequests = signature;
  const target = el("recent-requests");
  const focused = target.contains(document.activeElement) ? document.activeElement.dataset.requestId : null;
  if (!data.requests.length) {
    empty(target, 4, "No requests match the selected filters.");
    showRequestDetail(null);
    return;
  }
  target.replaceChildren(...data.requests.map(sample => {
    const button = action(sample.request_id.slice(0, 8), () => {
      showRequestDetail(sample);
      if (window.matchMedia("(max-width: 760px)").matches) el("request-detail-title").focus();
    });
    button.title = "Inspect " + sample.request_id;
    button.dataset.requestId = sample.request_id;
    const result = document.createElement("span");
    result.textContent = sample.outcome.replaceAll("_", " ");
    if (sample.outcome !== "completed") result.className = "detail-alert";
    return row(button, sample.revision ?? "—", result, sample.duration_ms + " ms");
  }));
  showRequestDetail(data.requests.find(sample => sample.request_id === (activeRequestId || selectedRequest)) || null);
  if (focused) {
    ([...target.querySelectorAll("button")].find(button => button.dataset.requestId === focused)
      || el("request-id")).focus({preventScroll: true});
  }
}

function searchRequests() {
  const field = el("request-id");
  const id = field.value.trim().toLowerCase();
  if (id && !/^[a-f0-9]{32}$/.test(id)) {
    field.setAttribute("aria-invalid", "true");
    el("request-results-status").textContent = "Enter a complete 32-character request ID.";
    field.focus();
    return;
  }
  field.removeAttribute("aria-invalid");
  if (!flags.demo && !token && !browserSession) {
    notice("Connect with an operator token to search requests.", true);
    return;
  }
  activeRequestId = id;
  notice("");
  loadRequests().catch(error => notice(error.message, true));
}
el("search-requests").addEventListener("click", searchRequests);
el("request-id").addEventListener("keydown", event => { if (event.key === "Enter") searchRequests(); });
el("request-outcome").addEventListener("change", searchRequests);
el("clear-request-filters").addEventListener("click", () => {
  el("request-id").value = "";
  el("request-outcome").value = "";
  activeRequestId = "";
  showRequestDetail(null);
  searchRequests();
});
el("copy-request-id").addEventListener("click", async () => {
  const id = selectedRequest;
  if (!id) return;
  try {
    await navigator.clipboard.writeText(id);
    if (selectedRequest === id) el("request-copy-status").textContent = "Request ID copied.";
  } catch {
    if (selectedRequest !== id) return;
    const field = el("request-trace-id");
    field.focus();
    field.select();
    el("request-copy-status").textContent = "Request ID selected. Use your device’s copy shortcut.";
  }
});

function readinessDrill(command) {
  return busyAction(async () => {
    const status = el("drill-status");
    const button = el(command === "interrupt" ? "interrupt-demo" : "recover-demo");
    button.disabled = true;
    try {
      await request("internal/operations/demo/readiness/" + command, {method:"POST"});
      status.textContent = command === "interrupt" ? "Fixture interrupted. Waiting for the monitor…" : "Fixture restored. Waiting for recovery confirmation…";
      for (let attempt = 0; attempt < 8; attempt += 1) {
        await new Promise(resolve => setTimeout(resolve, 1000));
        const data = await loadIncidents();
        const open = data.incidents.some(item => item.signal === "serving_readiness" && !item.resolved_at);
        if (open === (command === "interrupt")) {
          status.textContent = open ? "The monitor opened a readiness incident." : "Service restored and the readiness incident resolved.";
          return;
        }
      }
      status.textContent = "The monitor is still evaluating the readiness signal.";
    } finally {
      button.disabled = false;
    }
  });
}

el("interrupt-demo").addEventListener("click", () => readinessDrill("interrupt"));
el("recover-demo").addEventListener("click", () => readinessDrill("recover"));

const readinessStyles = {
  gpu: ["Real GPU serving", "chip", "cyan"],
  recovery_cost: ["Recovery and cost", "refresh", "violet"],
  staging: ["Staging controls", "ledger", "mint"],
};
const readinessLabels = {
  pending: "Pending", passed: "Passed", failed: "Failed", attested: "Attested", recorded: "Evidence recorded",
};

function badge(status) {
  const tag = document.createElement("span");
  tag.className = "readiness-status " + status;
  tag.textContent = readinessLabels[status] || "Pending";
  return tag;
}

const stagingIcons = {
  gpu: ["chip", "cyan"], canary: ["refresh", "violet"], integrations: ["layers", "blue"],
  recovery: ["check", "mint"], cost: ["bars", "cyan"],
};
let currentChecklist;
let evidenceEdit;
const evidenceDialog = el("evidence-dialog");

function updateDigestInput() {
  const measured = ["passed", "failed"].includes(el("evidence-status").value);
  el("evidence-sha-field").hidden = !measured;
  el("evidence-sha").required = measured;
}

function openEvidence(data, check) {
  const report = data.latest?.report;
  const current = report?.git_revision === data.deployed_git_revision;
  evidenceEdit = {git_revision: data.deployed_git_revision, name: check.name, base_review: data.latest?.id || null};
  el("evidence-dialog-title").textContent = check.name;
  el("evidence-scope").textContent = (data.demo ? "CPU demo workspace · " : "") +
    "Git revision " + data.deployed_git_revision.slice(0, 8);
  el("evidence-deployment").value = current ? report.deployment : "";
  el("evidence-deployment").readOnly = current;
  const options = check.attestation ? ["pending", "attested"] : ["pending", "passed", "failed"];
  el("evidence-status").replaceChildren(...options.map(status => new Option(readinessLabels[status], status)));
  el("evidence-status").value = check.status;
  el("evidence-detail").value = check.status === "pending" && check.detail === "Awaiting evidence." ? "" : check.detail;
  el("evidence-sha").value = check.sha256 || "";
  el("evidence-feedback").textContent = "";
  updateDigestInput();
  evidenceDialog.showModal();
}

function renderStagingChecklist(data) {
  const key = (data.latest?.id || "") + data.deployed_git_revision;
  if (key === currentChecklist) return;
  currentChecklist = key;
  const items = data.staging_checklist;
  const completed = items.filter(item => item.status === "recorded").length;
  el("staging-progress").textContent = completed + " of " + items.length + " areas recorded";
  el("staging-context").textContent = (data.demo ? "CPU demo workspace · " : "") +
    "Evidence for Git revision " + data.deployed_git_revision.slice(0, 8);
  el("staging-checklist").replaceChildren(...items.map(item => {
    const card = document.createElement("article");
    const [icon, color] = stagingIcons[item.key];
    const top = document.createElement("div");
    top.className = "staging-card-top";
    const mark = document.createElement("span");
    mark.className = "icon-box " + color;
    mark.setAttribute("aria-hidden", "true");
    const symbol = document.createElement("i");
    symbol.className = "icon " + icon;
    mark.append(symbol);
    top.append(mark, badge(item.status));
    const title = document.createElement("h4");
    title.textContent = item.title;
    const requirements = document.createElement("p");
    requirements.className = "muted";
    requirements.textContent = item.required;
    const checks = document.createElement("ul");
    checks.className = "staging-checks";
    for (const check of item.checks) {
      const row = document.createElement("li");
      const button = action(check.name, () => openEvidence(data, check));
      button.className = "staging-check-edit";
      button.setAttribute("aria-label", "Edit evidence for " + check.name);
      row.append(button, badge(check.status));
      if (check.status !== "pending" || check.detail !== "Awaiting evidence.") {
        const detail = document.createElement("p");
        detail.className = "muted";
        detail.textContent = check.detail;
        row.append(detail);
      }
      checks.append(row);
    }
    card.append(top, title, requirements, checks);
    return card;
  }));
}

el("evidence-status").addEventListener("change", updateDigestInput);
el("close-evidence").addEventListener("click", () => evidenceDialog.close());
el("evidence-form").addEventListener("submit", async event => {
  event.preventDefault();
  const save = el("save-evidence");
  if (save.disabled) return;
  const summary = el("evidence-detail").value.trim();
  if (!summary) {
    el("evidence-feedback").textContent = "Enter an evidence summary.";
    return;
  }
  save.disabled = true;
  try {
    const digest = el("evidence-sha").required ? el("evidence-sha").value : null;
    await request("internal/operations/production-review", {
      method: "PATCH",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({...evidenceEdit, deployment: el("evidence-deployment").value,
        check: {status: el("evidence-status").value, detail: summary, sha256: digest}}),
    });
    await loadReadiness();
    evidenceDialog.close();
    notice("Staging evidence saved.");
  } catch (error) {
    el("evidence-feedback").textContent = error.message.includes("readiness review changed")
      ? "This review changed. Close this form and reopen the check to see the latest evidence." : error.message;
  } finally {
    save.disabled = false;
  }
});

let readinessData;
let fleetRequested = false;
let fleetReading = false;
let fleetCheckedAt = 0;
let fleetConfigured = false;

let currentReadinessPane = "evidence";
const readinessPanels = [...document.querySelectorAll("[data-readiness-pane]")];
const readinessNav = [...document.querySelectorAll("[data-readiness-target]")];

function showReadinessPane(target) {
  currentReadinessPane = target;
  for (const pane of readinessPanels) pane.hidden = pane.dataset.readinessPane !== target;
  for (const button of readinessNav) {
    button.setAttribute("aria-pressed", String(button.dataset.readinessTarget === target));
  }
  if (target === "fleet" && readinessData) refreshFleet();
}

for (const button of readinessNav) {
  button.addEventListener("click", () => showReadinessPane(button.dataset.readinessTarget));
}
el("readiness-next").addEventListener("click", () => {
  showReadinessPane("launch");
  readinessNav.find(button => button.dataset.readinessTarget === "launch").focus();
});

let fleetDevices = [];

function memoryPercent(device) {
  const capacity = device.used_mib + device.free_mib;
  return Number.isFinite(capacity) && capacity > 0 ? 100 * device.used_mib / capacity : null;
}

function highLoad(device) {
  return device.current && (device.util_percent >= 90 || memoryPercent(device) >= 95);
}

function renderFleetRows() {
  const search = el("fleet-query").value.trim().toLowerCase();
  const filter = el("fleet-filter").value;
  const devices = fleetDevices.filter(device => {
    const matches = [device.model, device.id, device.node].some(value => value?.toLowerCase().includes(search));
    const category = filter === "all" || (filter === "current" && device.current)
      || (filter === "stale" && !device.current) || (filter === "pressure" && highLoad(device));
    return matches && category;
  });
  const total = fleetDevices.length;
  const fresh = fleetDevices.filter(device => device.current).length;
  for (const id of ["fleet-summary", "fleet-filters", "fleet-table"]) el(id).hidden = total === 0;
  el("fleet-fresh").textContent = fresh;
  el("fleet-stale").textContent = total - fresh;
  const measurable = fleetDevices.some(device => device.current &&
    (Number.isFinite(device.util_percent) || memoryPercent(device) !== null));
  el("fleet-pressure").textContent = measurable ? fleetDevices.filter(highLoad).length : "—";
  el("fleet-filter-count").textContent = devices.length + " of " + total + " GPUs";
  if (total && !devices.length) {
    empty(el("fleet-rows"), 5, "No GPUs match these filters.");
    return;
  }
  el("fleet-rows").replaceChildren(...devices.map(device => {
    const capacity = device.used_mib + device.free_mib;
    const memory = Number.isFinite(device.used_mib)
      ? device.used_mib.toFixed(0) + (Number.isFinite(capacity) ? " / " + capacity.toFixed(0) : "") + " MiB" : "—";
    const sample = device.sample_age_seconds === null ? "Unavailable"
      : (device.current ? "" : "Stale · ") + device.sample_age_seconds + " s ago";
    return row((device.model || "GPU") + " · " + device.id, device.node || "—",
      Number.isFinite(device.util_percent) ? device.util_percent.toFixed(1) + "%" : "—", memory, sample);
  }));
}

el("fleet-query").addEventListener("input", renderFleetRows);
el("fleet-filter").addEventListener("change", renderFleetRows);

function renderLaunch(data) {
  const {launch} = data;
  el("readiness-environment").textContent = data.demo ? "CPU demo workspace" : "Gateway workspace";
  el("readiness-gate-count").textContent = launch.recorded + " / " + launch.total;
  const meter = el("readiness-gate-meter");
  meter.max = launch.total;
  meter.value = launch.recorded;
  el("readiness-gate-state").textContent = launch.blocked ? launch.blocked + " failed"
    : launch.recorded < launch.total ? "Evidence incomplete"
    : data.demo ? "Demo evidence recorded" : "Evidence recorded";
  el("launch-scope").textContent = (launch.deployment || "No deployment review") + " · " +
    data.deployed_git_revision.slice(0, 8);
  const next = launch.gates.find(gate => gate.status === "failed") || launch.gates.find(gate => gate.status === "pending");
  el("launch-next").textContent = next?.title || "Review handover";
  el("launch-deployment").textContent = launch.deployment || (data.demo ? "CPU demo" : "Awaiting deployment evidence");
  el("launch-status").textContent = launch.blocked ? launch.blocked + " failed"
    : launch.recorded + " of " + launch.total + " recorded";
  el("launch-gates").replaceChildren(...launch.gates.map(gate => {
    const item = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = gate.title;
    item.append(name, badge(gate.status));
    if (gate === next) item.classList.add("launch-priority");
    return item;
  }));
  el("launch-integrations").replaceChildren(...launch.integrations.map(integration => {
    const item = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = integration.title;
    const status = badge(integration.configured ? "recorded" : "pending");
    status.textContent = integration.configured ? "Configured" : "Pending setup";
    item.append(name, status);
    return item;
  }));
  if (data.demo) {
    const empty = document.createElement("li");
    empty.className = "muted";
    empty.textContent = "Production connections are available on the managed gateway.";
    el("launch-integrations").append(empty);
  }
  el("launch-signoff").textContent = launch.signoff?.detail ||
    "Archive an operational sign-off from application, platform, and operations reviewers.";
  el("export-staging-handover").disabled = false;
}

el("export-staging-handover").addEventListener("click", async () => {
  try {
    const handover = await request("internal/operations/production-review/handover");
    downloadJson(handover, "staging-handover-" + handover.git_revision.slice(0, 8) + ".json");
  } catch (error) {
    notice(error.message, true);
  }
});

async function refreshFleet() {
  if (fleetReading) return;
  fleetReading = true;
  const button = el("refresh-fleet");
  const summary = el("fleet-status");
  button.disabled = true;
  summary.textContent = "Loading GPU inventory…";
  try {
    const result = await request("internal/operations/gpu-fleet");
    const messages = {
      demo: "CPU demo workspace · live NVIDIA metrics require a staging gateway.",
      disconnected: "A Prometheus source has not been configured.",
      unavailable: "The configured Prometheus source could not be reached.",
      empty: "The collector returned no GPU devices.",
      stale: "The collector returned no current samples.",
      live: "GPU samples from the configured Prometheus collector.",
    };
    summary.textContent = messages[result.state] + (result.truncated ? " Showing the first 256 devices." : "");
    fleetDevices = result.devices;
    renderFleetRows();
    fleetRequested = true;
    fleetCheckedAt = Date.now();
    fleetConfigured = !["demo", "disconnected"].includes(result.state);
  } catch (error) {
    fleetDevices = [];
    renderFleetRows();
    summary.textContent = error.message;
  } finally {
    fleetReading = false;
    button.disabled = false;
  }
}

el("refresh-fleet").addEventListener("click", refreshFleet);

function showReportFields() {
  const type = readinessData?.report_types.find(item => item.kind === el("intake-kind").value);
  if (!type) return;
  el("intake-first-label").textContent = type.files[0];
  const paired = type.files.length === 2;
  const gpu = type.kind === "gpu";
  el("intake-quality-criteria").hidden = !gpu;
  el("intake-quality-criteria").disabled = !gpu;
  el("intake-minimum-english").required = gpu;
  el("intake-minimum-arabic").required = gpu;
  el("intake-second-label").hidden = !paired;
  if (paired) el("intake-second-label").textContent = type.files[1];
  el("intake-second").hidden = !paired;
  el("intake-second").required = paired;
}

el("intake-kind").addEventListener("change", () => {
  el("intake-first").value = "";
  el("intake-second").value = "";
  showReportFields();
});
el("intake-form").addEventListener("submit", async event => {
  event.preventDefault();
  const button = el("run-intake");
  if (button.disabled || !readinessData) return;
  button.disabled = true;
  const status = el("intake-feedback");
  const review = readinessData;
  try {
    const files = [el("intake-first").files[0]];
    if (el("intake-second").required) files.push(el("intake-second").files[0]);
    if (files.some(file => !file) || files.reduce((total, file) => total + file.size, 0) > 500000) {
      throw new Error("Choose the required JSON files with a combined size below 500 KB.");
    }
    const reports = await Promise.all(files.map(async file => JSON.parse(await file.text())));
    const qualityCriteria = el("intake-kind").value === "gpu"
      ? Object.fromEntries(["english", "arabic", "citation", "extraction", "abstention"].map(name =>
          ["minimum_" + name, el("intake-minimum-" + name).value.trim() || null]))
      : undefined;
    await request("internal/operations/production-review/intake", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({git_revision: review.deployed_git_revision, deployment: el("intake-deployment").value,
        kind: el("intake-kind").value, base_review: review.latest?.id || null, reports, quality_criteria: qualityCriteria}),
    });
    el("intake-first").value = "";
    el("intake-second").value = "";
    await loadReadiness();
    status.textContent = "Reports processed and checklist updated.";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

let historyReading = false;

async function loadReviewHistory() {
  if (historyReading) return;
  historyReading = true;
  const status = el("history-status");
  status.textContent = "Loading archived reviews…";
  try {
    const filters = new URLSearchParams();
    for (const [field, id] of [["deployment", "history-deployment"], ["git_revision", "history-revision"]]) {
      const value = el(id).value.trim();
      if (value) filters.set(field, value);
    }
    const {reviews} = await request("internal/operations/production-review/history?" + filters.toString());
    for (const id of ["review-before", "review-after"]) {
      const select = el(id);
      select.replaceChildren(...reviews.map(review =>
        new Option(review.deployment + " · " + review.git_revision.slice(0, 8) + " · " + dateText(review.recorded_at), review.id)));
      select.disabled = reviews.length === 0;
    }
    if (reviews.length > 1) el("review-before").selectedIndex = 1;
    el("compare-evidence").disabled = reviews.length < 2;
    el("view-evidence").disabled = reviews.length === 0;
    el("evidence-comparison").hidden = true;
    el("evidence-comparison-tools").hidden = true;
    comparisonResult = null;
    status.textContent = reviews.length + " archived reviews";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    historyReading = false;
  }
}

el("review-history").addEventListener("toggle", () => {
  if (el("review-history").open) loadReviewHistory();
});
el("history-filters").addEventListener("submit", event => {
  event.preventDefault();
  loadReviewHistory();
});
let comparisonResult;

function showComparison() {
  if (!comparisonResult) return;
  const {before, after, comparing} = comparisonResult;
  const checks = [...new Set([...Object.keys(before), ...Object.keys(after)])];
  const changed = checks.filter(name => {
    const a = before[name], b = after[name];
    return a?.status !== b?.status || a?.detail !== b?.detail || a?.sha256 !== b?.sha256;
  });
  const visible = comparing && el("changed-evidence-only").checked ? changed : checks;
  const describe = item => item ? readinessLabels[item.status] + " · " + item.detail +
    (item.sha256 ? " · SHA-256 " + item.sha256.slice(0, 12) : "") : "Pending";
  el("evidence-comparison").querySelector("thead th:last-child").hidden = !comparing;
  const table = el("evidence-comparison-rows");
  if (!visible.length) empty(table, comparing ? 3 : 2, "No changed checks.");
  else table.replaceChildren(...visible.map(name => row(name, describe(before[name]),
    ...(comparing ? [describe(after[name])] : []))));
  el("evidence-comparison").hidden = false;
  el("evidence-comparison-tools").hidden = !comparing;
  el("history-status").textContent = comparing ? changed.length + " changed checks" : comparisonResult.label;
}

el("changed-evidence-only").addEventListener("change", showComparison);

async function viewArchivedEvidence(comparing) {
  const status = el("history-status");
  const ids = ["review-before", ...(comparing ? ["review-after"] : [])].map(id => el(id).value);
  if (ids.length === 2 && ids[0] === ids[1]) {
    status.textContent = "Choose two different reviews.";
    return;
  }
  const button = el(comparing ? "compare-evidence" : "view-evidence");
  button.disabled = true;
  try {
    const reviews = await Promise.all(ids.map(id => request("internal/operations/production-review/history/" + id)));
    const [before, after = {}] = reviews.map(review => review.report.checks);
    comparisonResult = {before, after, comparing, label: "Archived " + dateText(reviews[0].recorded_at)};
    showComparison();
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

el("compare-evidence").addEventListener("click", () => viewArchivedEvidence(true));
el("view-evidence").addEventListener("click", () => viewArchivedEvidence(false));

function renderReadiness(data) {
  readinessData = data;
  renderLaunch(data);
  if (!el("intake-kind").options.length) {
    el("intake-kind").replaceChildren(...data.report_types.map(item => new Option(item.title, item.kind)));
    showReportFields();
    el("run-intake").disabled = false;
  }
  if (data.latest?.report.git_revision === data.deployed_git_revision && !el("intake-deployment").value) {
    el("intake-deployment").value = data.latest.report.deployment;
  }
  if (activeView === "production-readiness" && currentReadinessPane === "fleet" &&
      (!fleetRequested || (fleetConfigured && Date.now() - fleetCheckedAt >= 30000))) refreshFleet();
  renderStagingChecklist(data);
  const {latest} = data;
  const report = latest?.report;
  const matches = report?.git_revision === data.deployed_git_revision;
  const cards = Object.entries(data.tracks).map(([track, names]) => {
    const [title, icon, color] = readinessStyles[track];
    const card = document.createElement("article");
    const heading = document.createElement("div");
    heading.className = "readiness-card-heading";
    const iconBox = document.createElement("span");
    iconBox.className = "icon-box " + color;
    iconBox.setAttribute("aria-hidden", "true");
    const mark = document.createElement("i");
    mark.className = "icon " + icon;
    iconBox.append(mark);
    heading.append(iconBox, badge(matches ? latest.tracks[track] : "pending"));
    const titleNode = document.createElement("h3");
    titleNode.textContent = title;
    const checks = document.createElement("ul");
    checks.className = "readiness-checks";
    for (const name of names) {
      const check = matches ? report.checks[name] : null;
      const item = document.createElement("li");
      const label = document.createElement("span");
      label.textContent = name;
      const detail = document.createElement("p");
      detail.className = "muted";
      detail.textContent = check?.detail || "Awaiting evidence.";
      item.append(label, badge(check?.status || "pending"), detail);
      checks.append(item);
    }
    card.append(heading, titleNode, checks);
    return card;
  });
  el("readiness-tracks").replaceChildren(...cards);
  const areas = data.staging_checklist;
  const recorded = areas.filter(item => item.status === "recorded").length;
  overviewOpenGates = areas.length - recorded;
  renderOverviewFocus();
  el("review-progress").textContent = recorded + " of " + areas.length;
  el("review-caption").textContent = "Staging areas recorded";
  const gpuStatus = matches ? latest.tracks.gpu : "pending";
  el("status-staging").textContent = readinessLabels[gpuStatus] || "Pending";
  el("status-staging").dataset.state = gpuStatus;
  el("overview-readiness-tracks").replaceChildren(...Object.entries(readinessStyles).map(([track, [title]]) => {
    const item = document.createElement("li");
    const label = document.createElement("span");
    label.textContent = title;
    item.append(label, badge(matches ? latest.tracks[track] : "pending"));
    return item;
  }));
  el("readiness-meta").textContent = matches
    ? report.deployment + " · " + report.git_revision.slice(0, 8) + " · archived " + dateText(latest.recorded_at)
    : latest ? "The latest archived review applies to a different code revision."
      : "No evidence archived for revision " + data.deployed_git_revision.slice(0, 8) + ".";
  el("import-readiness").disabled = !el("readiness-file").files.length;
}

async function loadReadiness() {
  try {
    renderReadiness(await request("internal/operations/production-review"));
  } catch (error) {
    overviewOpenGates = null;
    renderOverviewFocus();
    throw error;
  }
}

el("readiness-file").addEventListener("change", () => {
  el("import-readiness").disabled = (!flags.demo && !token && !browserSession) || !el("readiness-file").files.length;
});

el("import-readiness").addEventListener("click", () => busyAction(async () => {
  const file = el("readiness-file").files[0];
  if (!file || file.size > 24576) throw new Error("Choose a readiness report no larger than 24 KB.");
  await request("internal/operations/production-review", {
    method: "POST", headers: {"Content-Type": "application/json"}, body: await file.text(),
  });
  el("readiness-file").value = "";
  await loadReadiness();
  notice("Readiness review archived.");
}));

async function loadWorkloads() {
  const payload = await request("internal/operations/workloads?minutes=" + el("window").value);
  const rows = el("workload-rows");
  el("workload-policy").textContent = payload.shared ? "Shared replica quotas"
    : payload.enabled ? "Local workload quotas" : "Gateway-wide admission";
  if (!payload.workloads.length) {
    empty(rows, 5, "No workload catalog configured.");
  } else {
    rows.replaceChildren(...payload.workloads.map(item => row(item.name,
      item.inflight + " / " + item.max_inflight,
      item.admitted_last_minute + " / " + item.requests_per_minute,
      item.max_output_tokens, item.observed_requests,
    )));
  }
  const alerts = payload.alert_delivery;
  el("delivery-status").textContent = alerts.enabled
    ? "HTTPS delivery · " + (alerts.pending || 0) + " pending · " + (alerts.delivered || 0) +
      " delivered · " + (alerts.failed || 0) + " failed" +
      (alerts.pending_prior_receiver ? " · " + alerts.pending_prior_receiver + " held for prior receiver" : "")
    : "External notification receiver inactive.";
}

for (const [button, language, kind, workload] of [
  ["nawa-probe-en", "en", "document", "nawa-fixture"],
  ["nawa-probe-ar", "ar", "document", "nawa-fixture"],
  ["secondary-workload-probe", "en", "smoke", "platform-probes"],
]) {
  el(button).addEventListener("click", () => busyAction(async () => {
    const params = new URLSearchParams({kind, workload});
    const answer = await request("internal/operations/demo/probe/" + language + "?" + params.toString(), {method: "POST"});
    el("workload-probe-result").textContent = answer.workload + " · " + answer.answer +
      (answer.exact ? " · Exact match" : " · Mismatch");
  }));
}

async function initialize() {
  el("retry-access").hidden = true;
  try {
    flags = await request("operations/config");
    const demo = flags.demo === true;
    el("access-mode").textContent = demo ? "CPU demo workspace" : "Private gateway access";
    el("status-environment").textContent = demo ? "CPU demo" : "Managed gateway";
    el("access-description").textContent = demo
      ? "Use the sample credentials to explore the CPU demo workspace."
      : "Use your organization’s sign-in or a workspace access token.";
    el("organization-sign-in").hidden = !flags.browser_sso;
    if (demo) mountDemoForm();
    else mountOperatorForm();
    el("access-support-context").textContent = demo
      ? "Use the sample demo credentials provided on this page. If you’re in a private Codespace, GitHub controls access to its forwarded port."
      : "Contact your platform administrator for a workspace access token or to replace an expired token.";
    el("sign-out").hidden = false;
    el("sign-out").textContent = demo ? "Return to sign-in" : "Sign out";
    el("demo-home").hidden = !demo;
    for (const link of document.querySelectorAll(".demo-portfolio-link")) link.hidden = !demo;
    el("demo-probes").hidden = !demo;
    el("readiness-drill").hidden = !demo;
    el("workload-fixtures").hidden = !demo;
    el("workspace-name").firstChild.textContent = demo ? "CPU fixture workspace" : "Operator workspace";
    el("benchmark-policy").textContent = flags.synthetic_benchmarks ? "Synthetic only" : "Disabled by policy";
    el("run-benchmark").disabled = true;

    const access = new URL(location.href).searchParams.get("access");
    el("access-feedback").textContent = access === "expired" ? "Your operator access expired. Sign in again."
      : access === "signed-out" ? "You’re signed out."
      : access === "sso-error" ? "Organization sign-in could not be completed. Try again or contact support." : "";
    setConsoleVisible(false);
    if (!demo && flags.browser_sso && !access) {
      try {
        const session = await request("internal/operations/session", {validatingSession: true});
        if (session.browser_session) {
          browserSession = true;
          setDashboardPermissions(session.permissions);
          openConsole();
        }
      } catch (error) {
        if (error.status !== 401) el("access-feedback").textContent = "The sign-in service is temporarily unavailable.";
      }
    }
  } catch {
    el("access-feedback").textContent = "The gateway could not be reached.";
    el("retry-access").hidden = false;
  }
}
initialize();
setInterval(() => { if (!document.hidden && !busy) refresh(); }, 15000);

const sectionLinks = [...document.querySelectorAll("nav a")];
const workspaces = [...document.querySelectorAll("[data-workspace]")];
const mobileNav = el("mobile-nav-toggle");

function closeMobileNav() {
  mobileNav.setAttribute("aria-expanded", "false");
}

mobileNav.addEventListener("click", () => {
  mobileNav.setAttribute("aria-expanded", String(mobileNav.getAttribute("aria-expanded") !== "true"));
});
el("operations-navigation").addEventListener("click", event => {
  if (!event.target.closest("a")) return;
  closeMobileNav();
  if (mobileNav.getClientRects().length) mobileNav.focus();
});
el("operations-navigation").addEventListener("keydown", event => {
  if (event.key === "Escape" && mobileNav.getAttribute("aria-expanded") === "true") {
    closeMobileNav();
    mobileNav.focus();
  }
});
let activeView = null;

const evidenceDatasets = {
  "bilingual-v1": "Development set",
  "bilingual-holdout-v1": "Original holdout and regression",
  "bilingual-workstation-challenge-v1": "Fresh workstation challenge",
};
const evidencePrompts = {baseline: "Baseline", v1: "Prompt v1", v2: "Prompt v2", "task-routed": "Task-routed"};

function renderWorkstationScores(resetRuns = false) {
  const runs = workstationArchive.quality[el("workstation-corpus").value].runs;
  const selector = el("workstation-run");
  if (resetRuns) {
    selector.replaceChildren(...runs.map((run, index) => new Option(
      (evidencePrompts[run.variant] || run.variant) + " · " + run.max_output_tokens + " tokens"
        + (run.declared_capture_id ? " · linked capture" : ""), index,
    )));
    selector.value = String(runs.length - 1);
  }
  const results = runs[Number(selector.value)].by_language;
  el("workstation-language").replaceChildren(...[["en", "English"], ["ar", "Arabic"]].map(([key, label]) => {
    const result = results[key];
    const band = document.createElement("div");
    band.className = "language-result";
    const name = document.createElement("strong");
    name.textContent = label;
    const detail = document.createElement("span");
    detail.textContent = result.matched + " / " + result.attempted + " exact matches";
    const meter = document.createElement("meter");
    meter.max = result.attempted;
    meter.value = result.matched;
    meter.setAttribute("aria-label", label + " exact matches");
    band.append(name, detail, meter);
    return band;
  }));
}

async function loadWorkstationArchive() {
  if (workstationArchive || loadingWorkstation || el("operator-console").hidden) return;
  loadingWorkstation = true;
  el("retry-workstation").hidden = true;
  el("workstation-status").textContent = "Loading the workstation archive…";
  try {
    const archive = await request("internal/operations/workstation-evidence");
    const profiles = archive.session.profiles;
    const telemetry = archive.session.gpu_telemetry;
    const challenge = archive.quality["bilingual-workstation-challenge-v1"];
    const latest = Object.values(challenge.runs.at(-1).by_language);
    const format = (value, unit) => value.toLocaleString([], {maximumFractionDigits: 2}) + unit;
    el("workstation-device").textContent = archive.runtime.gpu;
    el("workstation-runtime").textContent = "vLLM " + archive.runtime.vllm + " · " + archive.runtime.platform;
    el("workstation-requests").textContent = profiles.reduce((total, profile) => total + profile.outcomes.completed, 0)
      + " / " + profiles.reduce((total, profile) => total + profile.requests, 0);
    el("workstation-recovery").textContent = archive.recovery.observed_unready_to_success_seconds + " s";
    el("workstation-availability").textContent = archive.recovery.gateway_unavailable_polls + " gateway-unavailable polls";
    el("workstation-quality").textContent = latest.reduce((total, language) => total + language.matched, 0)
      + " / " + latest.reduce((total, language) => total + language.attempted, 0);
    el("workstation-quality-status").textContent = challenge.criteria.status === "criteria_missed"
      ? "Local quality criteria missed" : "See archive for quality criteria";
    el("workstation-profiles").replaceChildren(...profiles.map(profile => row(
      profile.concurrency, profile.outcomes.completed + "/" + profile.requests,
      format(profile.successful_requests_per_second, ""), format(profile.p95_time_to_first_delta_ms, " ms"),
      format(profile.p95_completion_ms, " ms"),
    )));
    el("workstation-telemetry").textContent = telemetry.sample_count + " device samples · "
      + telemetry.observed_peak_utilization_pct + "% sampled peak utilization · "
      + telemetry.observed_peak_memory_used_mib.toLocaleString() + " MiB sampled peak VRAM";
    el("workstation-source").textContent = archive.date_utc + " UTC · Transcript-derived archive · "
      + "Live deployment status is tracked in Production readiness.";
    el("workstation-revision").textContent = archive.git_revision;
    const corpus = el("workstation-corpus");
    corpus.replaceChildren(...Object.keys(archive.quality).map(key => new Option(evidenceDatasets[key] || key, key)));
    corpus.value = "bilingual-workstation-challenge-v1";
    workstationArchive = archive;
    renderWorkstationScores(true);
    el("workstation-state").hidden = true;
    el("workstation-report").hidden = false;
  } catch (error) {
    workstationArchive = undefined;
    el("workstation-status").textContent = error.message;
    el("retry-workstation").hidden = false;
  } finally {
    loadingWorkstation = false;
  }
}

el("retry-workstation").addEventListener("click", loadWorkstationArchive);
el("workstation-corpus").addEventListener("change", () => renderWorkstationScores(true));
el("workstation-run").addEventListener("change", () => renderWorkstationScores());
el("download-workstation").addEventListener("click", () =>
  downloadJson(workstationArchive, "rtx3080-workstation-evidence.json"));

function showWorkspace(focusHeading = false) {
  const hash = window.location.hash.slice(1);
  const target = hash ? document.getElementById(hash) : null;
  const destination = target?.closest("[data-workspace]")?.dataset.workspace || "overview";
  const changed = activeView !== destination;
  activeView = destination;
  const readinessPane = target?.closest("[data-readiness-pane]")?.dataset.readinessPane;
  if (readinessPane) showReadinessPane(readinessPane);
  else if (destination === "production-readiness" && readinessData && currentReadinessPane === "fleet") refreshFleet();
  for (const view of workspaces) view.hidden = view.dataset.workspace !== destination;
  if (destination === "workstation-evidence") loadWorkstationArchive();
  if (destination === "release-quality") loadQuality();
  const selected = sectionLinks.find(link => link.hash === "#" + destination);
  const title = selected?.textContent.trim() || "Overview";
  el("view-title").textContent = title;
  el("mobile-view-title").textContent = title;
  for (const link of sectionLinks) {
    if (link === selected) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }

  if (!focusHeading && (!target || target.id === destination)) return;
  requestAnimationFrame(() => {
    if (target && target.id !== destination && !target.closest("[hidden]")) {
      target.scrollIntoView({block: "start"});
    } else if (changed) {
      window.scrollTo({top: 0, behavior: "instant"});
    }
    if (focusHeading && changed) {
      const heading = document.getElementById(destination)?.querySelector("h1, h2");
      if (heading) {
        heading.tabIndex = -1;
        heading.focus({preventScroll: true});
      }
    }
  });
}

window.addEventListener("hashchange", () => {
  if (flags.demo && location.hash === "#sign-in") {
    demoSignedIn = false;
    for (const dialog of document.querySelectorAll("dialog[open]")) dialog.close();
    setConsoleVisible(false);
    el("demo-username").focus();
    return;
  }
  showWorkspace(true);
});
showWorkspace();

function wireFilters(filterName, statusName, countId, noun, search, noMatches) {
  const filters = [...document.querySelectorAll("[data-" + filterName + "]")];
  const cards = [...document.querySelectorAll("[data-" + statusName + "]")];
  let selected = "all";
  const update = () => {
    const words = search?.value.trim().toLowerCase().split(/\s+/).filter(Boolean) || [];
    let visible = 0;
    for (const card of cards) {
      const text = card.textContent.toLowerCase();
      const matchesStatus = selected === "all" || card.getAttribute("data-" + statusName) === selected;
      card.hidden = !matchesStatus || !words.every(word => text.includes(word));
      if (!card.hidden) visible += 1;
    }
    if (noMatches) noMatches.hidden = visible !== 0;
    el(countId).textContent = visible + " of " + cards.length + " " + noun;
  };
  for (const filter of filters) {
    filter.addEventListener("click", () => {
      selected = filter.getAttribute("data-" + filterName);
      for (const button of filters) button.setAttribute("aria-pressed", String(button === filter));
      update();
    });
  }
  search?.addEventListener("input", update);
}

wireFilters("capability-filter", "capability-status", "capability-count", "capabilities", el("capability-search"), el("capability-empty"));


const finder = el("view-finder");
const finderQuery = el("finder-query");
const finderResults = el("finder-results");

const viewKeywords = {
  "#overview": "traffic latency slos handover telemetry",
  "#incidents": "alerts outage recovery",
  "#diagnostics": "request trace timing errors",
  "#workloads": "tenants quotas probes identities",
  "#catalog": "canary promotion rollback models",
  "#release-quality": "bilingual arabic english extraction citation abstention validation thresholds",
  "#benchmarks": "performance throughput comparison",
  "#workstation-evidence": "rtx 3080 archived gpu performance bilingual quality recovery",
  "#production-readiness": "staging evidence signoff",
};
const knownViews = [
  ...sectionLinks.map(link => ({
    label: link.textContent.trim(),
    url: link.hash,
    keywords: viewKeywords[link.hash] || "",
  })),
  {label: "GPU fleet", url: "#readiness-pane-fleet", keywords: "nvidia utilization vram memory dcgm"},
  {label: "Reports and history", url: "#readiness-pane-reports", keywords: "cost import evidence finops"},
  {label: "Launch review", url: "#readiness-pane-launch", keywords: "signoff checklist gates deployment"},
];

function showMatchingViews() {
  const words = finderQuery.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const matches = knownViews.filter(view =>
    words.every(word => (view.label.toLowerCase() + " " + view.keywords).includes(word)),
  );
  finderResults.replaceChildren(...matches.map(view => {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = view.url;
    link.textContent = view.label;
    link.addEventListener("click", () => finder.close());
    item.append(link);
    return item;
  }));
  el("finder-empty").hidden = matches.length !== 0;
}

function openFinder() {
  if (finder.open) return;
  finderQuery.value = "";
  showMatchingViews();
  finder.showModal();
}

el("find-view").addEventListener("click", openFinder);
finderQuery.addEventListener("input", showMatchingViews);
finderQuery.addEventListener("keydown", event => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  finderResults.querySelector("a")?.click();
});
document.addEventListener("keydown", event => {
  if (event.defaultPrevented || event.isComposing || finder.open || el("operator-console").hidden) return;
  const commandKey = (event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k";
  const slash = event.key === "/" && !event.metaKey && !event.ctrlKey && !event.altKey
    && !event.target.closest("input, textarea, select, [contenteditable]");
  if (commandKey || slash) {
    event.preventDefault();
    openFinder();
  }
});

function setDashboardPermissions(permissions) {
  currentPermissions = {read: false, operate: false, validate: false, promote: false, ...permissions};
  for (const [key, value] of Object.entries(currentPermissions)) document.body.dataset["can" + key[0].toUpperCase() + key.slice(1)] = String(value);
  el("permission-badge").textContent = currentPermissions.operate ? "Operator access"
    : currentPermissions.validate || currentPermissions.promote ? "Scoped release access" : "Read-only access";
  const labels = {read: "Read operations", operate: "Edit budgets and review documents", validate: "Validate candidates", promote: "Promote, canary and roll back"};
  el("access-permissions").replaceChildren(...Object.entries(labels).map(([key, label]) => {
    const group = document.createElement("div");
    const title = document.createElement("dt"); title.textContent = label;
    const value = document.createElement("dd"); value.textContent = currentPermissions[key] ? "Allowed" : "Not granted";
    group.append(title, value); return group;
  }));
  for (const id of ["budget-workload", "budget-minute", "budget-day", "budget-note"]) el(id).disabled = !currentPermissions.operate;
}

function controlCard(label, value, detail = "") {
  const card = document.createElement("article"); card.className = "control-card";
  const title = document.createElement("h4"); title.textContent = label;
  const amount = document.createElement("strong"); amount.textContent = value;
  const note = document.createElement("p"); note.className = "muted"; note.textContent = detail;
  card.append(title, amount, note); return card;
}

function renderBudgetEditor() {
  const item = dashboardControls?.workloads.find(item => item.name === el("budget-workload").value);
  el("save-budget").disabled = !item || !currentPermissions.operate;
  if (!item || budgetDirty) return;
  budgetVersion = item.version;
  el("budget-minute").value = item.tokens_per_minute ?? "";
  el("budget-day").value = item.tokens_per_day ?? "";
  el("budget-ceilings").textContent = "Approved ceilings · minute: " + (item.ceilings.tokens_per_minute ?? "not capped") + " · day: " + (item.ceilings.tokens_per_day ?? "not capped");
}

function budgetMeter(label, used, limit) {
  const wrapper = document.createElement("div"); wrapper.className = "budget-meter";
  const text = document.createElement("span"); text.textContent = label + " · " + used.toLocaleString() + " / " + (limit === null ? "not capped" : limit.toLocaleString());
  wrapper.append(text);
  if (limit !== null) {
    const meter = document.createElement("meter"); meter.min = 0; meter.max = limit; meter.value = Math.min(used, limit);
    meter.setAttribute("aria-label", label + ": " + used + " of " + limit); wrapper.append(meter);
    if (used > limit) wrapper.append(Object.assign(document.createElement("p"), {textContent: "Budget exceeded; new admissions are blocked."}));
  }
  return wrapper;
}

function renderLocalEvidence(evidence, matches) {
  el("download-current-evidence").disabled = !evidence;
  if (!evidence) {
    el("current-evidence-provenance").textContent = "No current local measurement archive is installed.";
    el("current-evidence-cards").replaceChildren(); return;
  }
  el("current-evidence-provenance").textContent = evidence.model + " · " + dateText(evidence.captured_at) + " · " + evidence.provenance;
  const cards = [];
  for (const [language, label] of [["en", "English document challenge"], ["ar", "Arabic document challenge"]]) {
    const result = evidence.quality[language];
    cards.push(controlCard(label, result.matched + " / " + result.attempted, "Real model · existing synthetic regression cases"));
  }
  const gate = controlCard("Model promotion", evidence.quality_gate_passed ? "Quality gate passed" : "Blocked by quality", "This measurement does not authorize production traffic.");
  gate.dataset.state = evidence.quality_gate_passed ? "passed" : "failed"; cards.push(gate);
  cards.push(controlCard("Real vLLM process recovery", evidence.recovery.observed_unready_to_success_seconds.toFixed(1) + " seconds", "One owned local process restart; gateway stayed reachable."));
  const count = evidence.profiles.reduce((sum, item) => sum + (item.outcomes.completed || 0), 0);
  cards.push(controlCard("Real-model load probes", count + " / " + evidence.profiles.reduce((sum, item) => sum + item.requests, 0), "Short synthetic responses; separate from document quality."));
  cards.push(controlCard("Deterministic fixture checks", evidence.fixtures.quality.en.matched + "/" + evidence.fixtures.quality.en.attempted + " EN · " + evidence.fixtures.quality.ar.matched + "/" + evidence.fixtures.quality.ar.attempted + " AR", "Protocol verification only · no GPU inference."));
  el("current-evidence-cards").replaceChildren(...cards);
  el("current-evidence-revision").textContent = "Measured revision " + evidence.git_revision.slice(0, 12) + (matches ? " · matches this deployment." : " · differs from this deployment; fresh acceptance is required for changed code.") + " Staging: pending.";
}

async function loadDashboardControls() {
  const requestId = ++dashboardControlsRequest;
  const data = await request("internal/operations/controls");
  if (requestId !== dashboardControlsRequest) return;
  dashboardControls = data;
  setDashboardPermissions(data.permissions);
  const selector = el("dashboard-model");
  selector.replaceChildren(...data.models.map(item => new Option(item.id, item.id)));
  selector.value = data.model; selector.disabled = data.models.length < 2 || busy || refreshing;
  el("model-control-state").textContent = data.model + (data.models.length === 1 ? " · One model deployment is configured." : " · Select a model in the header to switch its operational workspace.");
  el("model-limit-cards").replaceChildren(
    controlCard("Selected model", data.model, "Release controls apply to this model deployment."),
    controlCard("Context window", data.context_window_tokens === null ? "Runtime default" : data.context_window_tokens.toLocaleString() + " tokens", data.context_window_tokens === null ? "A gateway context limit is not configured." : "Input plus reserved output is checked before generation."),
    controlCard("Output maximum", data.max_output_tokens + " tokens", "Approved per-request maximum"),
    controlCard("Gateway concurrency", data.max_concurrent, data.quota_storage),
  );
  el("token-usage-basis").textContent = "Units: " + data.usage_basis + ". Usage includes active reservations and settled consumption over rolling windows. Unknown usage is not estimated. " + (data.quota_storage === "shared PostgreSQL" ? "Shared usage survives gateway restarts." : "Local usage counters reset on restart.");
  const cards = data.workloads.map(item => {
    const card = controlCard(item.name, "Token budget", item.allowed_models === null ? "Configured models permitted" : "Allowed models: " + (item.allowed_models.join(", ") || "none"));
    card.append(budgetMeter("Last minute", item.tokens_last_minute, item.tokens_per_minute), budgetMeter("Last 24 hours", item.tokens_last_day, item.tokens_per_day));
    return card;
  });
  el("token-budget-cards").replaceChildren(...cards);
  if (!cards.length) el("token-budget-cards").textContent = "No workload policies are configured for this model.";
  const selected = el("budget-workload").value;
  el("budget-workload").replaceChildren(...data.workloads.map(item => new Option(item.name, item.name)));
  if (data.workloads.some(item => item.name === selected)) el("budget-workload").value = selected;
  renderBudgetEditor();
  el("api-feature-coverage").replaceChildren(...data.api_features.map(item => controlCard(item.name, item.status === "implemented" ? "Available" : "Not implemented")));
  el("document-review-context").textContent = data.review_queue.synthetic
    ? "Synthetic document claims with independently authored evidence. Decisions persist in this local workspace."
    : data.review_queue.configured ? "Application-supplied reviewed facts. Decisions are verified before acceptance."
      : "No application review adapter is configured. Connect authorized, independently reviewed source facts to populate this queue.";
  renderLocalEvidence(data.local_evidence, data.evidence_matches_revision);
  const history = await request("internal/operations/controls/budget-history");
  if (requestId !== dashboardControlsRequest) return;
  el("budget-history").replaceChildren(...history.events.map(item => row(item.workload, dateText(item.changed_at * 1000), item.actor, item.detail.note)));
  if (!history.events.length) empty(el("budget-history"), 4, "No budget changes recorded.");
}

function renderDocumentReview() {
  const filter = el("document-review-filter").value;
  const cases = documentReviewCases.filter(item => filter === "all" || item.status === filter);
  if (!cases.some(item => item.id === selectedDocumentReview)) { selectedDocumentReview = cases[0]?.id ?? null; documentReviewVersion = null; }
  el("document-review-count").textContent = cases.length + " claims · " + documentReviewCases.filter(item => item.status === "pending").length + " awaiting review";
  el("document-review-list").replaceChildren(...cases.map(item => {
    const li = document.createElement("li");
    const button = document.createElement("button"); button.type = "button";
    button.textContent = item.claim.record_id + " · " + item.language.toUpperCase() + " · " + item.status;
    button.setAttribute("aria-pressed", String(item.id === selectedDocumentReview));
    button.addEventListener("click", () => { selectedDocumentReview = item.id; documentReviewVersion = null; renderDocumentReview(); el("document-review-detail-title").focus(); });
    li.append(button); return li;
  }));
  const item = cases.find(item => item.id === selectedDocumentReview);
  el("save-document-review").disabled = !item || item.status !== "pending" || !currentPermissions.operate;
  for (const key of ["decision", "source", "note"]) el("document-review-" + key).disabled = !item || item.status !== "pending" || !currentPermissions.operate;
  if (!item) {
    el("document-review-detail-title").textContent = "No claims in this queue";
    el("document-review-claim").textContent = ""; el("document-review-reference").textContent = "";
    el("document-review-facts").replaceChildren(); el("document-review-note").value = ""; return;
  }
  el("document-review-detail-title").textContent = item.claim.record_id + " · " + item.language.toUpperCase();
  el("document-review-claim").textContent = item.claim.field.replaceAll("_", " ") + " = " + item.claim.value;
  el("document-review-reference").textContent = item.source_reference + " · " + item.provenance + (item.actor ? " · " + item.status + " by " + item.actor : "");
  el("document-review-facts").replaceChildren(...item.evidence.map(source => row(source.source_id, source.fact.record_id, source.fact.field, source.fact.value)));
  if (documentReviewVersion !== item.version) {
    documentReviewVersion = item.version;
    el("document-review-source").replaceChildren(new Option("Select a source", ""), ...[...new Set(item.evidence.map(source => source.source_id))].map(source => new Option(source, source)));
    el("document-review-source").value = item.selected_source || "";
    el("document-review-note").value = item.note || "";
    el("document-review-decision").value = item.status === "rejected" ? "reject" : "accept";
  }
}

async function loadDocumentReviews() {
  const result = await request("internal/operations/controls/reviews");
  documentReviewCases = result.cases; renderDocumentReview();
}

el("budget-workload").addEventListener("change", () => {budgetDirty = false; el("budget-note").value = ""; renderBudgetEditor();});
for (const key of ["budget-minute", "budget-day", "budget-note"]) el(key).addEventListener("input", () => {budgetDirty = true;});
el("reload-controls").addEventListener("click", () => {budgetDirty = false; loadDashboardControls().catch(error => notice(error.message, true));});
el("budget-editor").addEventListener("submit", event => {
  event.preventDefault();
  if (!currentPermissions.operate || !dashboardControls) return;
  const body = {version: budgetVersion, tokens_per_minute: el("budget-minute").value ? Number(el("budget-minute").value) : null,
    tokens_per_day: el("budget-day").value ? Number(el("budget-day").value) : null, note: el("budget-note").value.trim()};
  busyAction(async () => {
    await request("internal/operations/controls/workloads/" + encodeURIComponent(el("budget-workload").value) + "/budget", {method: "PATCH", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
    budgetDirty = false; el("budget-note").value = ""; await loadDashboardControls(); el("budget-feedback").textContent = "Budget saved. New admissions use these limits.";
  });
});
el("document-review-filter").addEventListener("change", renderDocumentReview);
el("reload-document-reviews").addEventListener("click", () => loadDocumentReviews().catch(error => notice(error.message, true)));
el("document-review-form").addEventListener("submit", event => {
  event.preventDefault();
  if (!currentPermissions.operate || !selectedDocumentReview) return;
  const body = {version: documentReviewVersion, decision: el("document-review-decision").value, source: el("document-review-source").value || null, note: el("document-review-note").value.trim()};
  busyAction(async () => {
    await request("internal/operations/controls/reviews/" + selectedDocumentReview, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
    el("document-review-feedback").textContent = "Review decision recorded."; await loadDocumentReviews();
  });
});
el("download-current-evidence").addEventListener("click", () => {if (dashboardControls?.local_evidence) downloadJson(dashboardControls.local_evidence, "local-validation-evidence.json");});
el("dashboard-model").addEventListener("change", () => busyAction(async () => {
  const model = dashboardControls?.models.find(item => item.id === el("dashboard-model").value);
  if (!model?.console_path || model.id === dashboardControls.model) return;
  if (budgetDirty || el("document-review-note").value.trim()) throw new Error("Finish or clear the current budget or review draft before switching models.");
  const destination = new URL(model.console_path, location.origin);
  if (destination.origin !== location.origin) throw new Error("Model switching requires the same private gateway origin.");
  const previousBase = base;
  try {
    base = new URL("../", destination);
    const session = await request("internal/operations/session", {validatingSession: true});
    flags = await request("operations/config"); setDashboardPermissions(session.permissions);
    history.replaceState(null, "", destination.href + "#model-controls");
    overview = undefined; auditCursors = [0]; qualityEvents = []; qualitySelection = null; benchmarkReports = [];
    workstationArchive = undefined; documentReviewCases = []; selectedDocumentReview = null; documentReviewVersion = null;
    el("revisions").replaceChildren(); showWorkspace();
  } catch (error) {base = previousBase; throw error;}
}));

let developmentPlanSignature = "";
async function loadDevelopmentPlan() {
  try {
    const plan = await request("internal/operations/development-plan");
    const signature = JSON.stringify(plan);
    if (signature !== developmentPlanSignature) {
      window.renderDevelopmentPlan(el("development-plan-dashboard"), plan, "", 2);
      developmentPlanSignature = signature;
    }
  } catch (error) {
    developmentPlanSignature = "";
    el("development-plan-dashboard").textContent = "Development plan unavailable. " + error.message;
  }
}
