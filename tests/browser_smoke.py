"""Run the CPU demo against a real Chromium browser on a temporary database."""

import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

import httpx
from playwright.sync_api import expect, sync_playwright


def wait_for_demo(origin: str, process: subprocess.Popen) -> None:
    deadline = monotonic() + 15
    with httpx.Client(trust_env=False, timeout=1) as client:
        while monotonic() < deadline and process.poll() is None:
            try:
                if client.get(origin + "/healthz").is_success:
                    return
            except httpx.TransportError:
                sleep(0.1)
    raise RuntimeError("CPU demo server failed to start")


def exercise_console(page, origin: str) -> None:
    page.goto(origin + "/ops/operations/#readiness-pane-launch")
    page.get_by_role("button", name="Use demo credentials").click()
    page.get_by_role("button", name="Sign in", exact=True).click()
    expect(page.locator("#readiness-pane-launch")).to_be_visible()
    page.get_by_role("button", name="Find a view").click()
    page.get_by_role("searchbox").fill("VRAM")
    page.get_by_role("link", name="GPU fleet", exact=True).click()
    expect(page.locator("#readiness-pane-fleet")).to_be_visible()
    page.get_by_role("link", name="Capabilities", exact=True).click()
    expect(page.get_by_text("17 of 17 capabilities")).to_be_visible()
    page.get_by_role("searchbox", name="Search capabilities").fill("no-such-capability")
    expect(page.get_by_text("No capabilities match the selected filters.")).to_be_visible()
    page.get_by_role("searchbox", name="Search capabilities").fill("real gpu model serving")
    page.get_by_role("link", name="View GPU evidence").click()
    expect(page.locator("#workstation-requests")).to_have_text("80 / 80")
    expect(page.locator("#workstation-quality")).to_have_text("13 / 18")
    page.get_by_label("Dataset").select_option("bilingual-v1")
    page.get_by_label("Prompt run").select_option(index=0)
    expect(page.get_by_text("3 / 9 exact matches")).to_be_visible()
    with page.expect_download() as download:
        page.get_by_role("button", name="Download archive").click()
    assert download.value.suggested_filename == "rtx3080-workstation-evidence.json"
    page.locator("#operations-navigation").get_by_role("link", name="Overview", exact=True).click()
    attention = page.get_by_role("region", name="Operator attention")
    expect(attention).to_contain_text("Staging evidence needs review")
    attention.get_by_role("link", name="Review launch gates").click()
    expect(page.locator("#readiness-pane-launch")).to_be_visible()
    page.locator("#operations-navigation").get_by_role("link", name="Incident center", exact=True).click()
    page.get_by_role("button", name="Simulate outage").click()
    expect(page.locator("#drill-status")).to_contain_text("The monitor opened a readiness incident.", timeout=12_000)
    page.locator("#operations-navigation").get_by_role("link", name="Overview", exact=True).click()
    expect(attention).to_contain_text("Active endpoint unavailable")
    expect(attention.get_by_role("link", name="Inspect serving revisions")).to_have_attribute("href", "#serving-revisions")
    page.locator("#operations-navigation").get_by_role("link", name="Incident center", exact=True).click()
    queue = page.get_by_role("region", name="Incident queue")
    queue.get_by_label("Status", exact=True).select_option("unacknowledged")
    expect(queue.get_by_role("button")).to_have_count(1)
    page.get_by_role("button", name="Acknowledge incident", exact=True).click()
    expect(queue.get_by_text("No incidents match your filters.")).to_be_visible()
    queue.get_by_label("Status", exact=True).select_option("open")
    expect(page.locator("#incident-detail-state")).to_have_text("Acknowledged")
    page.get_by_role("button", name="Restore service").click()
    expect(page.locator("#drill-status")).to_contain_text("Service restored", timeout=12_000)
    queue.get_by_label("Status", exact=True).select_option("resolved")
    queue.get_by_label("Search incidents").fill("nonexistent incident")
    expect(queue.get_by_text("No incidents match your filters.")).to_be_visible()
    queue.get_by_label("Search incidents").clear()
    expect(page.locator("#incident-detail-state")).to_have_text("Resolved")
    page.locator("#operations-navigation").get_by_role("link", name="Overview", exact=True).click()
    expect(attention).to_contain_text("Staging evidence needs review")
    page.get_by_role("button", name="Send English probe").click()
    expect(page.locator("#probe-result")).to_contain_text("Exact match")
    page.locator("#operations-navigation").get_by_role("link", name="Request diagnostics", exact=True).click()
    page.locator("#recent-requests").get_by_role("button").first.click()
    trace = page.get_by_label("Request ID", exact=True)
    request_id = trace.input_value()
    assert len(request_id) == 32
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.get_by_role("button", name="Copy ID", exact=True).click()
    expect(page.locator("#request-copy-status")).to_have_text("Request ID copied.")
    assert page.evaluate("navigator.clipboard.readText()") == request_id
    page.get_by_role("button", name="Clear filters").click()
    field = page.get_by_label("Exact request ID")
    field.fill(request_id.upper())
    field.press("Enter")
    expect(trace).to_have_value(request_id)
    expect(page.locator("#recent-requests").get_by_role("button")).to_have_count(1)
    page.get_by_role("button", name="Clear filters").click()
    page.get_by_label("Outcome", exact=True).select_option("workload_admission_unavailable")
    expect(page.locator("#request-results-status")).to_have_text("No requests match the selected filters.")


def exercise_gpu_intake_criteria(page, origin: str) -> None:
    page.goto(origin + "/ops/operations/#readiness-pane-reports")
    page.get_by_role("button", name="Use demo credentials").click()
    page.get_by_role("button", name="Sign in", exact=True).click()
    expect(page.locator("#intake-form")).to_be_visible()
    page.locator("#intake-kind").select_option("gpu")
    expect(page.locator("#intake-quality-criteria")).to_be_visible()
    expect(page.locator("#intake-minimum-english")).to_have_value("")
    expect(page.locator("#intake-minimum-arabic")).to_have_value("")
    page.locator("#intake-deployment").fill("browser-test")
    file = {"name": "authored.json", "mimeType": "application/json", "buffer": b"{}"}
    page.locator("#intake-first").set_input_files(file)
    page.locator("#intake-second").set_input_files(file)
    assert not page.locator("#intake-form").evaluate("form => form.checkValidity()")
    precise = "0.90000000000000000000000000001"
    page.locator("#intake-minimum-english").fill("1")
    page.locator("#intake-minimum-arabic").fill(precise)
    page.locator("#intake-minimum-citation").fill("1")
    page.locator("#intake-minimum-abstention").fill("1")
    assert page.locator("#intake-form").evaluate("form => form.checkValidity()")
    # Transport-only assertion: do not store fabricated GPU reports in the demo review.
    pattern = "**/internal/operations/production-review/intake"
    page.route(pattern, lambda route: route.fulfill(status=201, content_type="application/json", body="{}"))
    with page.expect_request(pattern) as sent:
        page.locator("#run-intake").click()
    payload = json.loads(sent.value.post_data)
    assert payload["quality_criteria"] == {
        "minimum_english": "1", "minimum_arabic": precise, "minimum_citation": "1",
        "minimum_extraction": None, "minimum_abstention": "1",
    }
    expect(page.locator("#intake-feedback")).to_have_text("Reports processed and checklist updated.")
    page.locator("#intake-kind").select_option("restore")
    expect(page.locator("#intake-quality-criteria")).to_be_hidden()
    page.locator("#intake-first").set_input_files(file)
    with page.expect_response(pattern) as other_response:
        with page.expect_request(pattern) as other:
            page.locator("#run-intake").click()
    assert other_response.value.status == 201
    assert "quality_criteria" not in json.loads(other.value.post_data)
    expect(page.locator("#intake-feedback")).to_have_text("Reports processed and checklist updated.")
    page.unroute(pattern)
    page.locator("#intake-kind").select_option("gpu")
    page.set_viewport_size({"width": 390, "height": 844})
    expect(page.locator("#intake-quality-criteria")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def exercise_rehearsal(page, origin: str) -> None:
    page.goto(origin + "/portfolio/")
    page.get_by_role("button", name="Start guided demo").click()
    expect(page.get_by_text("Rehearsal complete. The regression was blocked and stable was restored.")).to_be_visible(
        timeout=90_000,
    )
    expect(page.locator("#summary-regression")).to_have_text("11 / 12 · Blocked")
    expect(page.locator("#summary-restored")).to_have_text("stable")
    page.get_by_role("button", name="View audit trail").click()
    expect(page.get_by_text("Generation 4 · rollback")).to_be_visible()
    with page.expect_download() as download:
        page.get_by_role("link", name="Download run evidence").click()
    assert download.value.suggested_filename == "gpu-operations-rehearsal.json"


def exercise_release_quality(page, origin: str) -> None:
    page.goto(origin + "/ops/operations/#catalog")
    expect(page.get_by_role("heading", name="Sign in to GPU Operations")).to_be_visible()
    page.get_by_role("button", name="Use demo credentials").click()
    page.get_by_role("button", name="Sign in", exact=True).click()
    for revision, result in (("regressed", "blocked"), ("candidate", "approved")):
        revision_row = page.locator("#revisions").get_by_role("row").filter(has_text=revision)
        revision_row.get_by_role("button", name="Validate").click()
        expect(page.locator("#release-result")).to_contain_text(f"{revision} {result}")
    page.locator("#operations-navigation").get_by_role("link", name="Release quality", exact=True).click()
    expect(page.locator("#quality-detail-title")).to_have_text("candidate approved")
    page.get_by_label("Baseline validation").select_option("1")
    compared = page.locator("#quality-comparison-scores").get_by_role("row").filter(has_text="Citation")
    expect(compared.get_by_role("cell").nth(2)).to_contain_text("3/4 → 4/4")
    expect(compared.get_by_role("cell").nth(2)).to_contain_text("+25 percentage points")
    changes = page.get_by_role("region", name="Changes by case")
    expect(changes.get_by_text("New failures · 0", exact=True)).to_be_visible()
    expect(changes.get_by_text("Recovered cases · 1", exact=True)).to_be_visible()
    expect(changes.get_by_text("Persistent failures · 0", exact=True)).to_be_visible()
    expect(changes.get_by_text("holdout-source-01-ar", exact=True)).to_be_visible()
    with page.expect_download() as comparison_download:
        page.get_by_role("button", name="Export comparison JSON", exact=True).click()
    assert comparison_download.value.suggested_filename == "release-quality-comparison-1-to-2.json"
    comparison = json.loads(Path(comparison_download.value.path()).read_text())
    assert comparison["scores"]["citation"]["ar"]["exact_match_delta_pp"] == 25
    assert comparison["case_changes"]["recovered_cases"] == ["holdout-source-01-ar"]
    assert comparison["baseline"]["generation"] == 1 and comparison["selected"]["generation"] == 2
    page.get_by_label("Decision", exact=True).select_option("blocked")
    expect(page.locator("#quality-detail-title")).to_have_text("regressed blocked")
    expect(page.get_by_label("Baseline validation")).to_be_disabled()
    citation = page.get_by_role("row").filter(has_text="Citation")
    expect(citation.get_by_role("cell").nth(2)).to_contain_text("3/4")
    expect(citation.get_by_role("cell").nth(2)).to_contain_text("Failed")
    expect(page.locator("#quality-cases").get_by_text("holdout-source-01-ar", exact=True)).to_be_visible()
    with page.expect_download() as download:
        page.get_by_role("button", name="Export JSON", exact=True).click()
    assert download.value.suggested_filename == "release-quality-1.json"

    page.locator("#operations-navigation").get_by_role("link", name="Release control").click()
    start = page.get_by_role("button", name="Start canary", exact=True)
    start.click()
    review = page.get_by_role("dialog")
    expect(review).to_contain_text("5% of eligible requests will route to candidate")
    review.get_by_role("button", name="Cancel").click()
    expect(start).to_be_visible()
    start.click()
    review.get_by_role("button", name="Apply 5% canary").click()
    expect(page.locator("#canary-summary")).to_contain_text("candidate · 5%")
    page.get_by_role("button", name="Stop canary", exact=True).click()
    review.get_by_role("button", name="Stop canary", exact=True).click()
    expect(start).to_be_visible()


def exercise_mobile_quality(page, origin: str) -> None:
    page.goto(origin + "/ops/operations/")
    page.get_by_role("button", name="Use demo credentials").click()
    page.get_by_role("button", name="Sign in", exact=True).click()
    page.locator("#mobile-nav-toggle").click()
    page.locator("#operations-navigation").get_by_role("link", name="Release quality", exact=True).click()
    expect(page.locator("#mobile-nav-toggle")).to_have_attribute("aria-expanded", "false")
    expect(page.get_by_role("heading", name="Release quality", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Export JSON", exact=True)).to_be_enabled()
    page.get_by_label("Baseline validation").select_option("1")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for table in page.locator(".quality-scores").all():
        assert table.evaluate("(table) => table.parentElement.scrollWidth <= table.parentElement.clientWidth")
    page.locator("#mobile-nav-toggle").click()
    page.locator("#operations-navigation").get_by_role("link", name="Overview", exact=True).click()
    expect(page.get_by_role("region", name="Operator attention")).to_be_visible()
    expect(page.locator("#serving-revisions")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#mobile-nav-toggle").click()
    page.locator("#operations-navigation").get_by_role("link", name="Incident center", exact=True).click()
    expect(page.get_by_role("region", name="Incident queue")).to_be_visible()
    page.locator("#incident-list").get_by_role("button").first.click()
    expect(page.locator("#incident-detail-title")).to_be_focused()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#mobile-nav-toggle").click()
    page.locator("#operations-navigation").get_by_role("link", name="Request diagnostics", exact=True).click()
    page.locator("#recent-requests").get_by_role("button").first.click()
    expect(page.locator("#request-detail-title")).to_be_focused()
    expect(page.get_by_role("button", name="Copy ID", exact=True)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def exercise_dashboard_controls(page, origin: str) -> None:
    page.goto(origin + "/ops/operations/#model-controls")
    page.get_by_role("button", name="Use demo credentials").click()
    page.get_by_role("button", name="Sign in", exact=True).click()
    expect(page.get_by_role("heading", name="Models & token budgets")).to_be_visible()
    page.get_by_label("Tokens per minute", exact=True).fill("3000")
    page.get_by_label("Tokens per 24 hours", exact=True).fill("20000")
    page.get_by_label("Reason for change").fill("Synthetic dashboard verification")
    page.get_by_role("button", name="Save budget", exact=True).click()
    expect(page.locator("#budget-feedback")).to_contain_text("Budget saved")
    expect(page.locator("#budget-history")).to_contain_text("Synthetic dashboard verification")
    page.get_by_role("link", name="Document review", exact=True).click()
    page.get_by_role("button", name="LM-47 · EN · pending", exact=True).click()
    page.get_by_label("Supporting source").select_option("S14")
    page.get_by_label("Review note", exact=True).fill("Checked the record and source facts")
    page.get_by_role("button", name="Record decision", exact=True).click()
    expect(page.locator("#message")).to_contain_text("does not verify")
    page.get_by_label("Supporting source").select_option("S28")
    page.get_by_role("button", name="Record decision", exact=True).click()
    expect(page.locator("#document-review-feedback")).to_contain_text("decision recorded")
    page.get_by_label("Review status", exact=True).select_option("all")
    page.get_by_role("button", name="LM-47 · EN · accepted", exact=True).click()
    expect(page.locator("#document-review-note")).to_be_disabled()
    page.get_by_role("link", name="GPU evidence", exact=True).click()
    expect(page.get_by_role("heading", name="Latest local validation")).to_be_visible()
    expect(page.locator("#current-evidence-cards")).to_contain_text("5 / 9")
    expect(page.locator("#current-evidence-cards")).to_contain_text("Blocked by quality")
    expect(page.locator("#current-evidence-revision")).to_contain_text("Staging: pending")
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#mobile-nav-toggle").click()
    page.locator("#operations-navigation").get_by_role("link", name="Models & budgets", exact=True).click()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def exercise_development_phases(page, origin: str) -> None:
    page.goto(origin + '/ops/operations/#roadmap')
    page.get_by_role('button', name='Use demo credentials').click()
    page.get_by_role('button', name='Sign in', exact=True).click()
    root = page.locator('#development-plan-dashboard')
    expect(root.locator('.phase-card')).to_have_count(7)
    expect(root).to_contain_text('Overall release: blocked')
    expect(root).to_contain_text('0/30 pairs')
    root.get_by_role('button', name='Local work', exact=True).click()
    expect(root.locator('.phase-card:visible')).to_have_count(4)
    root.get_by_role('button', name='Needs review', exact=True).click()
    expect(root.locator('.phase-card:visible')).to_have_count(1)
    root.locator('.phase-card:visible summary').click()
    expect(root).to_contain_text('explicit final-run resumption')
    root.get_by_role('button', name='All phases', exact=True).click()
    root.get_by_role('link', name='Open release control', exact=True).click()
    expect(page).to_have_url(origin + '/ops/operations/#catalog')
    page.goto(origin + '/portfolio/#development-phases')
    root = page.locator('#development-plan-portal')
    expect(root.locator('.phase-card')).to_have_count(7)
    root.get_by_role('button', name='Needs environment', exact=True).click()
    expect(root.locator('.phase-card:visible')).to_have_count(4)
    root.get_by_role('button', name='All phases', exact=True).click()
    expect(root.get_by_role('link', name='Open release control', exact=True)).to_have_attribute('href', '/ops/operations/#catalog')
    page.set_viewport_size({'width': 390, 'height': 844})
    expect(root.locator('.phase-card')).to_have_count(7)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.goto(origin + '/ops/operations/#roadmap')
    page.get_by_role('button', name='Use demo credentials').click()
    page.get_by_role('button', name='Sign in', exact=True).click()
    expect(page.locator('#development-plan-dashboard .phase-card')).to_have_count(7)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.route('**/demo/development-plan', lambda route: route.fulfill(status=503, json={'detail': 'unavailable'}))
    page.goto(origin + '/portfolio/#development-phases')
    expect(page.locator('#development-plan-portal')).to_contain_text('Development plan unavailable')
    expect(page.locator('#development-plan-portal .phase-card')).to_have_count(0)
    page.unroute('**/demo/development-plan')


def exercise_approval_policy_visibility(page, origin: str) -> None:
    # Browser transport fixture; actual app-reconstruction behavior is tested with SQLite/ASGI.
    mode = {'value': 'foreign'}
    release_writes = []
    page.on('request', lambda request: release_writes.append(request.url)
            if '/internal/releases/' in request.url and request.method != 'GET' else None)

    def response(route):
        upstream = route.fetch()
        data = upstream.json()
        data['release']['approval'] = {'revision': 'candidate', 'passed': True}
        data['release']['canary'] = {'revision': 'candidate', 'percent': 5}
        data['canary'].update(max_percent=10, expired=False, evidence={'samples': 10, 'minimum_samples': 5,
                              'success_percent': 100, 'p95_ms': 1, 'passed': True, 'degraded': False})
        data['approval_policy'] = {'scope': 'gateway-process', 'approval_present': True,
            'owner_matches': False, 'process_rebuild_required': mode['value'] == 'rebuild',
            'requires_revalidation': True, 'candidate_routing_paused_by_owner': True}
        if mode['value'] == 'unknown':
            data['approval_policy'] = None
        route.fulfill(response=upstream, json=data)

    pattern = '**/internal/operations/overview*'
    page.route(pattern, response)
    page.goto(origin + '/ops/operations/#catalog')
    page.get_by_role('button', name='Use demo credentials').click()
    page.get_by_role('button', name='Sign in', exact=True).click()
    expect(page.locator('#approval-policy-summary')).to_have_text('Fresh validation required after gateway change')
    expect(page.locator('#canary-summary')).to_contain_text('traffic held by ownership')
    expect(page.locator('#set-canary')).to_be_disabled()
    candidate = page.locator('#revisions').get_by_role('row').filter(has_text='candidate')
    expect(candidate.get_by_role('button', name='Promote', exact=True)).to_be_disabled()
    expect(candidate).to_contain_text('Stored canary · ownership held')
    expect(page.get_by_role('button', name='Stop stored canary', exact=True)).to_be_enabled()
    mode['value'] = 'rebuild'; page.locator('#account-menu summary').click(); page.get_by_role('button', name='Refresh workspace', exact=True).click()
    expect(page.locator('#approval-policy-summary')).to_have_text('Gateway process rebuild required')
    expect(candidate.get_by_role('button', name='Validate', exact=True)).to_be_disabled()
    mode['value'] = 'unknown'; page.locator('#account-menu summary').click(); page.get_by_role('button', name='Refresh workspace', exact=True).click()
    expect(page.locator('#approval-policy-summary')).to_have_text('Approval ownership unavailable')
    expect(page.locator('#set-canary')).to_be_disabled()
    expect(candidate).to_contain_text('Stored canary · ownership unavailable')
    assert release_writes == []
    page.unroute(pattern)
    page.locator('#account-menu summary').click(); page.get_by_role('button', name='Refresh workspace', exact=True).click()
    expect(page.locator('#approval-policy-summary')).to_have_text('Persistent evidence approval · restart limitation')
    page.set_viewport_size({'width': 390, 'height': 844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def main() -> None:
    with TemporaryDirectory() as directory, socket.create_server(("127.0.0.1", 0)) as listener:
        fd = listener.fileno()
        origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
        env = {**os.environ, "PLATFORM_DEMO_OPERATIONS_DB": str(Path(directory) / "state.sqlite3")}
        with subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "rehearsal.operations_demo:create_app", "--factory", "--fd", str(fd)],
            pass_fds=(fd,), env=env,
        ) as process:
            try:
                wait_for_demo(origin, process)
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch()
                    try:
                        exercise_console(browser.new_page(), origin)
                        exercise_gpu_intake_criteria(browser.new_page(), origin)
                        exercise_rehearsal(browser.new_page(), origin)
                        exercise_release_quality(browser.new_page(), origin)
                        exercise_mobile_quality(browser.new_page(viewport={"width": 390, "height": 844}), origin)
                        exercise_dashboard_controls(browser.new_page(), origin)
                        exercise_development_phases(browser.new_page(), origin)
                        exercise_approval_policy_visibility(browser.new_page(), origin)
                    finally:
                        browser.close()
            finally:
                process.terminate()


if __name__ == "__main__":
    main()
