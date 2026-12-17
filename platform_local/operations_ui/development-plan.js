"use strict";

window.renderDevelopmentPlan = function(root, plan, consoleBase = null, headingLevel = 3) {
  const node = (tag, text, className) => {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (className) element.className = className;
    return element;
  };
  const notice = node("p", "Project planning snapshot · " + plan.planning_as_of + ". " + plan.scope, "phase-scope");
  const summary = node("div", undefined, "phase-summary");
  summary.append(node("strong", "Overall release: " + plan.release_status),
    node("span", "Final held-out evaluation: " + plan.final_evaluation));
  const review = plan.review;
  const count = review.reviewed_pairs === null ? "unavailable" : `${review.reviewed_pairs}/${review.required_pairs}`;
  summary.append(node("span", `Recorded label review: ${review.status} · ${count} pairs`));
  const priority = node("p", "Next local priority: " + plan.priority, "phase-priority");
  const filters = node("div", undefined, "phase-filters");
  filters.setAttribute("role", "group"); filters.setAttribute("aria-label", "Filter development phases");
  const countLabel = node("p", "", "phase-count"); countLabel.setAttribute("role", "status");
  const grid = node("div", undefined, "phase-grid");
  const entries = plan.phases.map(phase => {
    const card = node("article", undefined, "phase-card"); card.dataset.phaseId = phase.id;
    card.append(node("span", phase.status, "phase-status"), node(headingLevel === 2 ? "h2" : "h3", phase.title),
      node("p", phase.current, "phase-current"), node("p", "Remaining: " + phase.remaining));
    const detail = node("details"); detail.append(node("summary", "Next step and prerequisites"),
      node("p", phase.next_step), node("p", "Requires: " + phase.prerequisite)); card.append(detail);
    const links = node("div", undefined, "phase-links");
    if ((consoleBase === "" || consoleBase === "/ops/operations/") && /^[a-z-]+$/.test(phase.workspace)) {
      const action = node("a", phase.action); action.href = consoleBase + "#" + phase.workspace; links.append(action);
    }
    const url = new URL(phase.evidence_url);
    if (url.origin === "https://github.com" && url.pathname.startsWith("/shah-hussain-bangash/private-gpu-inference-platform/blob/quality/bilingual-evidence/docs/")) {
      const evidence = node("a", "Evidence and limits"); evidence.href = url.href; links.append(evidence);
    }
    card.append(links); grid.append(card);
    return {phase, card};
  });
  const buttons = [];
  for (const [key, label] of [["all", "All phases"], ["local", "Local work"], ["review", "Needs review"], ["environment", "Needs environment"]]) {
    const button = node("button", label); button.type = "button"; button.dataset.phaseFilter = key;
    button.setAttribute("aria-pressed", String(key === "all")); buttons.push(button); filters.append(button);
    button.addEventListener("click", () => {
      for (const other of buttons) other.setAttribute("aria-pressed", String(other === button));
      let visible = 0;
      for (const {phase, card} of entries) {
        card.hidden = !(key === "all" || (key === "local" ? phase.local : phase.dependency === key));
        if (!card.hidden) visible++;
      }
      countLabel.textContent = `${visible} of ${entries.length} phases`;
    });
  }
  countLabel.textContent = `${entries.length} of ${entries.length} phases`;
  root.replaceChildren(notice, summary, priority, filters, countLabel, grid,
    node("p", "View-only plan. These links do not start inference, approve labels, change a release or provision infrastructure.", "phase-scope"));
};
