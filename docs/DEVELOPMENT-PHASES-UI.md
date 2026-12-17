# Development phases in the dashboard and portal

The existing operations roadmap and portfolio portal now expose the seven remaining phases: release-state reliability, network diagnosis, GPU supervision, bilingual acceptance, application integration, intended-environment release/recovery and matched cost validation. Each shows demonstrated foundations, remaining work, next step, prerequisites, evidence/limits and the existing relevant console view. Filters cover all phases, local work, independent review and environment dependencies; categories overlap where local preparation can proceed before environment acceptance.

## Status and authority

The shared `platform_local.development_plan` catalog supplies both views. The planning snapshot is explicitly dated 17 December 2026 and is distinct from serving telemetry. Release is blocked and final evaluation paused under the existing owner instruction. Recorded label-review status/count comes from the existing bounded metadata manifest, bound to the frozen corpus SHA-256. The API never reads the held-out cases. Missing, malformed, oversized or mismatched metadata displays unavailable rather than zero progress or a passing result. An approved recorded review updates the bilingual card to final-evaluation pending; it does not resume inference or allow a release. Reviewer names/references and free-form manifest fields are not exposed.

`GET /internal/operations/development-plan` requires the existing operations reader authorization and uses no-store caching. The demo portal's `GET /demo/development-plan` intentionally exposes only the same public project catalog/review summary and its configured demo console path, with no-store caching. Neither endpoint has a write action. Both views share one DOM renderer, using textContent and restricted evidence/navigation links; no HTML injection, provision/start/review-approval/promotion control is added. A plan load failure visibly reports unavailable. The console refreshes changed plan data without resetting filters/details for identical responses.

The dashboard keeps `#roadmap` links compatible and labels the workspace Development phases. The portal adds `#development-phases`, a navigation link and the same plan. Its source/document links now target the existing candidate branch. Console links in the portal appear only for the known integrated demo path. Standalone portal operation still supplies the plan without guessing another console address.

This is **tracking and navigation for remaining work**, not completion of the seven underlying engineering/acceptance phases. Actual startup, independent bilingual review, real-model evaluation/rollout/recovery, representative authorized application acceptance, live staging and attributable cost results remain open. The existing Arabic abstention regression, switchback timeout and failed diagnostic attempts remain preserved.

## Verification

Native Windows Python 3.14.8: **33 tests / 5.428 s / no skips**, including eight new methods. Tests cover the shared catalog, required phase details, copied response isolation, review metadata bounds/binding, unavailable states, private-field omission, no automatic resumption after a recorded approval, public demo and protected reader API access, HTTP405 for writes and unchanged release state. An old HTML test now checks the shared seven-phase API rather than the replaced twelve static roadmap cards.

Local Chromium checks passed on an owned temporary loopback CPU demo/database at **1440×1000 and 390×844**, with zero page-script errors and no horizontal overflow. Browser checks exercise both views, filter counts (7 all / 4 local / 1 review / 4 environment), details, console navigation and explicit API-failure display. The owned test server stopped afterward. Three JavaScript syntax checks passed. CI repeats these browser checks in the existing full workflow.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_development_phase_ui test_development_plan test_operations_platform test_dashboard_controls
node --check platform_local/operations_ui/development-plan.js
node --check platform_local/operations_ui/ops.js
node --check rehearsal/dashboard/portfolio.js
python -m rehearsal.documentation_links
```

[Dashboard screenshot](images/development-phases-dashboard-desktop.png) · [Portal desktop](images/development-phases-portal-desktop.png) · [Portal mobile](images/development-phases-portal-mobile.png). All screenshots are sanitized authored CPU-demo views, not real GPU or enterprise acceptance.

For an isolated local demonstration, select an unused port and a new demo database via `PLATFORM_DEMO_OPERATIONS_DB`, then run the existing operations demo. Do not point it at the original running dashboard/database. Open `/ops/operations/#roadmap`, choose Use demo credentials and Sign in; the portal is `/portfolio/#development-phases`. A separately launched local preview is not an external deployment or replacement of existing services.

[Provenance](../evidence/development-plan-ui-provenance-2026-12-17.json) binds sources/screenshots, protected inputs and 206 preserved prior artifacts. [Prior CI](../evidence/capture-marker-ci-50018866957.json) belongs to source `c1d50f5`, not this change. Current tested source/merge, CI and skips are in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). No new real-model measurements, model/WSL startup, existing credential/settings/shared-state change, paid infrastructure, external deployment or merge. [Acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain.
