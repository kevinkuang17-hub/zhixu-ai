# Website Intelligence — Historical Task Ledger and Auto-Capture Closure

Last reconciled: 2026-12-05
Branch: `feat/wsi-background-crawl-resume`
Base: `main`

## Product decision (preserve; do not re-plan)

Website Intelligence is a **general-purpose authorized website capture and analysis engine**. OurTeacher is the first reference/acceptance target, not a hard-coded product scope. The same engine must support other authorized HTTPS websites with different structures, navigation, page types, and modules. Do not hard-code OurTeacher page categories or a fixed business-module catalog.

The intended user flow is: enter a website URL -> identify the site and its real content -> derive a capture plan from observed pages -> discover pages recursively within the authorized scope -> capture structure/assets/interaction states -> compare versions and reference/target pages -> create page-level engineering tasks -> re-capture and verify completed work.

The user should not have to write a natural-language collection brief for ordinary site discovery. Optional human notes may refine scope, but cannot be a prerequisite for URL recognition or plan generation.

## Recovered historical decisions

- 2026-12-03: define Website Intelligence as shared long-term infrastructure for the Pet Center and future modules; discover pages automatically, inspect safe dialogs/states, inventory assets, compare reference and Zhixu pages, convert gaps into engineering tasks, and detect site-version changes.
- 2026-12-04: use an independent Chrome extension plus the Zhixu backend; avoid a PowerShell-dependent manual workflow. Use an isolated Chromium Worker for public authorized pages and a normal logged-in browser session/extension for pages requiring sign-in.
- Maintain strict authorization boundaries: no login/CAPTCHA/robots/access-control bypass, no credential/cookie/browser-storage export, no third-party source-code or unlicensed asset copying, and no automatic business-changing actions (purchase, redeem, submit, delete, publish, etc.).
- OurTeacher reference paths include `/next/chat` and `/uploads/pet_view_0713`; these are acceptance examples, not exclusive supported paths.
- Historical delivery order: release/deployment wiring -> authenticated same-origin page discovery and recursive capture -> OurTeacher home and growth archive -> screenshot side-by-side and visual diff -> asset inventory -> page/component mapping and engineering tasks -> production deployment and end-to-end acceptance.
- User repeatedly required preserving completed work and the existing task ledger; do not rebuild already merged or deployed capabilities.

## Existing implementation — preserve and reuse

- PR #93: V1 authorized Playwright capture CLI; page discovery, lazy-load scrolling, safe interaction probing, semantic page structure, navigation, controls, image/video metadata, version diff, target-page mapping and engineering suggestions.
- PR #101: V2 admin control plane, authorization target registry/path allowlists, MySQL 8 jobs/pages, isolated Chromium Worker, lease/heartbeat/retry/cancellation, DNS/public-IP and robots/path scope checks, results/manifest endpoints, deployment wiring.
- PR #103: on-demand screenshot visual diff endpoint (verify current merge/base status before changing).
- PR #125: dedicated Manifest V3 Chrome extension for current-tab semantic capture on normally logged-in pages. V1 limitation: current tab only; user opens pages separately; no automatic navigation, modal probing, or screenshots.
- PR #126: package/publish extension in product release workflow.
- Current production report supplied by user on 2026-12-05: MySQL 8.0.46 migration completed; `zhixu-ai`, `zhixu-mysql`, and `zhixu-wsi-worker` healthy; 34 WSI tests passed. This confirms deployed infrastructure and those tests, not successful live-site capture or complete feature acceptance.
- Main currently has periodic monitoring controls and Worker scheduling/change-alert persistence. The user subsequently deployed the WSI build and reported the 34-test pass.

## Known gaps — work only on these; update statuses with evidence

1. **URL-first UI and queue connection**: current page still contains a required `request` textarea and a front-end keyword-only planner. Replace this with URL-first behavior. For an already authorized target/path, create a real MySQL capture job directly. For a new target, prefill authorization details and retain the selected page/depth plan until the user confirms authorization; then create the full job. Do not silently widen an existing path allowlist.
2. **Actual site-derived plan and dynamic module inventory**: plan/module catalog must be produced from captured page evidence, not keyword guesses or a fixed OurTeacher taxonomy. Clearly distinguish preliminary URL normalization from evidence-backed analysis.
3. **Logged-in multi-page traversal**: extend the current-tab Chrome extension flow into an explicitly authorized, same-origin/path-scoped continuation workflow. Do not export credentials or browser storage; use the user's normal logged-in browser context.
4. **Safe interaction/state coverage**: improve tabs, disclosures, declared dialogs and page-state inventory only. Destructive, transactional, personal-data-changing and game actions remain manual.
5. **Assets and visual evidence**: complete resource inventory and authorized demo-data screenshots; keep screenshots disabled for real personal/student data. Finish side-by-side comparison and pixel/semantic diff.
6. **Reference-to-product page mapping**: map observed reference pages and components to Zhixu pages; identify missing/unmatched pages and components.
7. **Engineering task closure**: convert verified differences into deduplicated page-level tasks with priority, evidence, source/target mapping, acceptance checks and status; after implementation re-capture and verify.
8. **Version monitoring/alerts**: validate baseline, schedule, persisted change records and central alert UI on production; keep authorization expiry/revocation cancellation behavior.
9. **End-to-end acceptance**: run OurTeacher home and growth-archive captures as the first reference acceptance, then run at least one unrelated authorized site to prove generality. Verify MySQL records, manifests, page hierarchy, asset inventory, result quality, retries, and no false-success rows.

## Current branch change

- Replaced the required natural-language collection brief with URL-first capture controls.
- For an already registered, usable origin and path, the URL form submits a real capture job to the existing MySQL jobs API.
- For a new origin, it pre-fills the existing authorization form and carries the selected page/depth/interaction settings into the first full capture job after explicit authorization.
- Existing authorization scope is never expanded automatically; a URL outside the registered path prefix is rejected with an actionable message.
- Existing manual job creation, batch creation, monitoring, target management, result pages, and Chrome extension remain in place.
- Added a contract test for the URL-to-job behavior.
- This branch change is **not yet CI-verified, merged, deployed, or live-site accepted**.

## WSI-02 batch — evidence-derived structural understanding

- Added generic structural page archetypes derived from the observed DOM inventory: navigation hubs, form workflows, data tables/grids, media-rich pages, sectioned content, semantic articles, and visible dialog states.
- Each archetype carries a bounded confidence score and compact evidence signals/counts; the output does not copy page body text into the classification evidence.
- Preserved the legacy `page_categories` and `classification_method=keyword_rules_v1` for compatibility. New fields are additive: `understanding_method`, `page_archetypes`, `classification_evidence`, and `understanding_confidence`.
- Added these fields to the existing Worker metadata allowlist so they persist with the existing MySQL page metadata.
- Added a visible per-page evidence panel to the existing results view, including archetype labels, confidence, and structural evidence counts.
- Corrected URL whitespace validation to use the intended whitespace regular expression; added a UI contract assertion for the validator and result panel.
- Added generic-site regression tests proving the structural labels come from observed page structure and do not require OurTeacher-specific categories.
- This batch is **not yet CI-verified, merged, deployed, or live-site accepted**. The labels are deterministic structural heuristics, not an LLM or semantic understanding claim.

## WSI-03 batch — authorized Chrome multi-page traversal

- Added an admin-only scope lookup endpoint that returns only an active, unexpired target's registered path prefixes for the requested HTTPS origin.
- The extension retrieves that scope through the existing first-party administrator session; it does not read or export cookies, browser storage, passwords, or tokens.
- Reworked the extension flow into a bounded breadth-first traversal of visible same-origin links, with a user-selectable page cap of 5, 10, or 20.
- Every candidate URL is checked against the server-returned path prefixes before navigation. Cross-origin URLs and identifier-like path segments are skipped; query parameters associated with sensitive data are removed.
- Each page is submitted through the existing server-side capture endpoint, which independently revalidates authorization and persists a separate MySQL page/job record.
- The traversal uses the user's current tab and attempts to restore its original URL at the end. Keep the extension popup open during the run.
- Added tests for admin-only scope lookup, bounded traversal, origin/path checks, no browser storage access, and page-limit UI.
- This batch is **not yet CI-verified, merged, deployed, or live-site accepted**. Same-origin activeTab permission behavior, popup lifetime during longer crawls, runtime restoration and per-page MySQL persistence require Chrome end-to-end validation.

## WSI-04 batch — persistent background crawl and checkpoints

- Moved the multi-page crawl orchestration out of the popup into the Manifest V3 background service worker.
- Added durable crawl state in `chrome.storage.local`: origin, server-approved path prefixes, active tab, original URL, frontier queue, visited URLs, per-page saved job keys, current URL, status, timestamps and last error.
- Added a background alarm to resume queued work after each page and after browser startup/extension installation.
- Popup is now a start/status/stop control panel; closing the popup no longer owns the crawl loop.
- Added pause-on-error behavior and an explicit stop control. Each page is checkpointed after its existing server-side upload succeeds.
- Existing server-side authorization is rechecked for scope lookup and every page upload; no cookie or browser storage export was introduced.
- Added contract tests for storage, alarms, resume, status and stop wiring.
- Updated CI concurrency so a newer pull-request validation does not cancel an in-progress WSI acceptance run; the prior run was cancelled before a complete result could be recorded.
- This batch is **not yet CI-verified, merged, deployed, or Chrome-runtime accepted**. MV3 alarm timing, service-worker suspension, activeTab permission across navigation, browser restart recovery and actual MySQL page persistence must be validated in Chrome before claiming production readiness.

## WSI-05 batch — extension dialog, tab and disclosure inventory

- Extended the existing Chrome extension semantic DOM capture to record visible dialog/modal containers, visible tabs, active tab panels and expanded disclosure controls.
- Records bounded labels, headings, accessibility relationships and child/text counts; it does not collect form values or invoke controls.
- Kept the existing server upload route and MySQL persistence path; the new fields are additive to the page metadata payload.
- Added regression coverage for the new inventory fields and observational-only behavior.
- The server-side Playwright capture already has a separate safe-interaction classification/probing pipeline. This extension batch adds the missing visible-state inventory to the browser-session capture path rather than duplicating that pipeline.
- This batch is **not yet CI-verified, merged, deployed, or browser-session accepted**. Verify returned metadata and results UI rendering in a real authorized Chrome session before marking complete.

## WSI-05 validation correction

- CI exposed one brittle test assertion: the selector strings are embedded in a JavaScript function string and therefore escaped in the source file. Updated the assertion to check the escaped selector representation rather than changing runtime behavior.
- Re-run CI is required; do not mark WSI-05 accepted until it passes.

## WSI-06 batch — expanded page asset inventory

- Extended the existing extension asset inventory without replacing the established capture/upload pipeline.
- Added bounded extraction for image and picture sources, srcset candidates, video posters, audio/video sources, SVG image references, icon/preload/stylesheet links and CSS background-image URLs.
- Asset URLs are normalized through the existing HTTPS URL sanitizer; query parameters matching sensitive-key rules are removed. Duplicate kind+URL pairs are collapsed.
- Added regression coverage for the new asset inventory categories.
- Added source-page association to each asset record and exposed source-page/srcset evidence in the existing results page; the worker already allows `asset_metadata` through its bounded metadata field list.
- This batch is **not yet CI-verified, merged, deployed, or browser-session accepted**. Validate actual source-set resolution, CSS URL parsing, resource counts, metadata persistence and results-page rendering in an authorized Chrome session.

## WSI-06 batch — asset load quality and deduplication diagnostics

- Reused the existing Playwright asset inventory and MySQL `asset_metadata` / `asset_summary` persistence path; no parallel asset subsystem or schema was introduced.
- Image elements now record browser-observed load status (`loaded`, `failed`, `pending`) using completion and natural dimensions.
- Audio/video elements record readiness-based load status.
- Asset records retain source page URL and reference count, allowing cross-element duplicate references to be reported without duplicating URL records.
- Per-page asset summary now includes status counts, duplicate references, image dimension gaps and a bounded failed-resource list.
- Results UI displays the quality summary and failed-resource examples.
- Added regression coverage for load status and quality diagnostics.
- Browser-observed status is not a universal HTTP availability test: CSS backgrounds, srcset candidates not selected by the browser, fonts and linked stylesheets may remain `unknown`. A full authorized network-response audit is still a later acceptance item.
- This batch is **not yet CI-verified, merged, deployed, or Chrome-session accepted**.

## WSI-06 batch — authorized network response audit

- Added Playwright page-level response and request-failure listeners for image, media, font, stylesheet and script resource types.
- Audit records are bounded (up to 1,000 responses and 500 failures per page), retain HTTP status / resource type / failure reason, and normalize/redact URLs before persistence.
- Resource audit only records URLs accepted by the existing explicit resource-origin authorization policy; the request route guard remains unchanged and continues blocking out-of-scope requests.
- Added `network_resource_audit` to the existing worker metadata allow-list so records persist through the established MySQL page metadata path.
- Results page now shows observed response counts, failed requests and HTTP error examples.
- Added regression contract coverage for bounded collection, event wiring, metadata persistence and UI display.
- This is browser-observed network evidence for the main Playwright capture page, not a full browser-wide proxy log. Service-worker internals and browser cache semantics can affect observed events. It remains **not CI-verified, not deployed, and not real-site accepted** until CI and authorized browser tests pass.

## WSI-07 existing capability audit — avoid duplicate implementation

- Re-read the existing task implementation before adding new code. The repository already contains `compare_site_features`, conservative page matching, heading/section/navigation/control/asset/module gap calculations, target-capture-quality review, and JSON feature-gap report generation.
- The admin workflow already supports selecting another completed capture job, loading either Playwright manifests or Chrome-extension page rows from MySQL, generating a feature-gap report, auditing the comparison action, and downloading the report.
- The results page already exposes the two-job comparison form and feature-gap report status. This is existing functionality and is **not reimplemented**.
- The same existing pipeline already generates evidence-backed development task JSON and provides an admin action to import reviewed tasks into the unified engineering task center.
- Remaining WSI-07 work is validation and coverage of real reference/target captures, especially route/page matching confidence, incomplete target handling, asset/navigation gaps, and report persistence/download under an authorized admin session.
- WSI-08 task generation/import is likewise existing code; remaining work is validating deduplication, task lifecycle and links back to source capture evidence rather than building a second task generator.

## WSI-09 batch — centralized version-change alert panel

- Reused the existing authorized-target API fields populated by the Worker: `monitor_last_change_detected`, `monitor_last_change_summary`, `monitor_last_at`, and `monitor_last_job_id`.
- Added a central alert panel to the existing Website Intelligence admin page. It lists targets whose latest monitor run detected a change and links directly to the persisted capture result.
- The panel is hidden when there are no active change flags and is refreshed from the existing MySQL-backed target API; no duplicate alert table or parallel notification store was introduced.
- Added UI contract assertions for the central panel, alert rows, evidence link, and target filtering.
- This is a latest-state summary, not a full historical notification inbox or read/acknowledgement workflow. Historical alert retention, acknowledgement, and runtime verification remain open.
- CI for the preceding network-audit/test-fix batch passed in run 755 (source validation, MySQL schema validation, Chrome packaging, desktop builds, and artifact checks). Deployment and release publication were skipped; production state is unchanged.
- This batch is **not yet CI-verified, deployed, or browser-session accepted** until its own CI and authorized admin runtime checks pass.

## WSI-09 batch — monitoring history from existing capture jobs

- Added a dedicated monitoring-history view to the existing admin center.
- History is sourced from the existing MySQL-backed jobs API and filtered by `trigger_type=monitor`; it reuses persisted job status, origin, start URL, creation time, error summary, and manifest link.
- Shows the latest 50 monitoring jobs returned by the existing jobs endpoint. It does not create a duplicate history table or alter job persistence.
- Added regression assertions for history panel, monitor-job filtering, and evidence links.
- Historical acknowledgement/read state is not implemented; this view is an auditable run history, while the central panel remains the latest detected-change summary.
- CI run 758 passed all required source, MySQL schema, extension, desktop build and artifact verification jobs. Deployment and release publication were skipped.
- This history UI batch remains **not CI-verified, not deployed, and not admin-browser accepted** pending its own CI and runtime verification.

## WSI-08 batch — engineering task evidence backlink

- Reused the existing `website_intelligence_sync_development_tasks` import route and `ZhixuEngineeringTask.evidence_url` field.
- Imported WSI proposals now store a direct link to the originating capture-results page, while the existing description continues to retain capture job key, source page URL, page level, task type, reason and evidence summary.
- Existing deterministic WSI task IDs and task-key uniqueness checks remain the deduplication mechanism; duplicate proposals are skipped and concurrent uniqueness conflicts roll back the import transaction.
- Added regression coverage for deduplication and source-capture backlink behavior.
- No new task table, task generator, or alternate engineering workflow was introduced.
- CI run 761 for the prior monitoring-history batch is still reported pending by GitHub; do not treat it as passed. This source change is not yet CI-verified, deployed, or validated through an authenticated admin browser session.

## WSI-08/10 batch — queue a verification recapture when an imported task is accepted

- Extended the existing engineering-task transition endpoint; no new scheduler, task table, or capture queue was introduced.
- When an administrator transitions an imported `website_intelligence` task to `accepted`, the endpoint extracts its source capture job key and exact source page URL from the existing evidence-backed task description.
- It checks that the source capture succeeded and the original target authorization is still active and unexpired, then revalidates the exact URL against the stored origin/path allowlist.
- It creates one deterministic `task_verify` capture job per engineering task, reusing the original target, bounded page/depth limits and capture modules. Screenshots remain disabled for this verification run.
- Repeated attempts cannot create a second verification job because the job key is deterministic and checked in MySQL.
- The Worker still performs its own target, scope and DNS checks before browser execution. No authorization is expanded automatically.
- API response reports whether a verification job was queued. This batch does **not yet compare the new result to the original gap or auto-accept the task**; result-to-task linkage and automatic gap resolution remain open.
- Regression test added for authorization checks, exact source-page URL, deterministic job identity and queued verification metadata.
- Historical CI state has since been superseded by run 769 on commit `98c524f`, which completed successfully. That validates the source/test/build checks in that run, but does not prove this subsequent deployment-trigger correction is covered or deployed.

## WSI verification transition correction

- Corrected the trigger point: the bounded verification recapture is queued when the engineering task transitions to `deployed`, not when it transitions to `accepted`.
- The task therefore remains in `deployed` while the verification capture runs. `accepted` remains the separate final human approval after evidence review.
- This avoids marking a task accepted before its post-deployment verification has even completed.
- Updated the regression test to assert the deployment transition.
- The existing queueing logic still requires the original capture to have succeeded, the target authorization to be active and unexpired, and the exact source page URL to remain within the authorized path scope.
- Automatic comparison, result-to-task persistence, and automatic gap-resolution status are still outstanding.


## CI status correction — deployment-trigger batch

- Run 769 for commit `98c524f` completed successfully (GitHub Actions conclusion: success).
- Run 772 for the deployment-trigger correction at commit `41ab0c3` is queued/pending; the source-validation and MySQL-schema jobs have not started at the latest check.
- The PR remains open and mergeable. No production deployment has been performed.

## WSI deployment verification gate hardening

- Tightened the existing deployment transition for `website_intelligence` engineering tasks.
- Deployment is now rejected (transaction rolled back) if the source capture job reference is absent, the source capture did not succeed, the source target is unavailable/revoked/expired, or the exact source page cannot be normalized within the authorized path prefixes.
- Existing deterministic verification jobs are reused, so retrying the deployment transition does not create duplicate verification jobs.
- The API returns a specific conflict code and operator-facing message rather than silently allowing a WSI task to deploy without a verification run.
- Added regression assertions for each rejection condition and idempotent job lookup.
- This hardening does not yet implement automatic comparison or task result persistence; those remain the next WSI-10 items.
- CI run 773 for the prior ledger update was queued at the last check. This batch is not yet CI-verified or deployed.

## WSI-10 batch — automatic verification comparison and evidence persistence

- The Worker now recognizes deterministic `task_verify` jobs and finds the matching deployed engineering task by the verification key derived from its task key.
- It resolves the original successful capture from the source job key recorded in the task description, validates both manifest paths remain inside the configured artifact root, and compares the original and verification manifests using the existing `compare_manifests` engine.
- It writes an atomic JSON evidence report under `task-verifications/<task_key>/`, including source/verification job keys, both manifest references, change counts and an explicit human-review requirement.
- It appends a concise result to the original MySQL engineering task description, guarded against duplicate persistence.
- Automated comparison does not accept or close a task. Administrator review remains mandatory.
- Fixed source-page URL extraction to use a whitespace-safe URL pattern.
- Added regression tests for comparison, task evidence persistence, artifact-root confinement and the no-auto-accept rule.
- This batch is committed to the feature branch; CI, deployment and live MySQL/Worker verification are still pending.

## WSI-10 follow-up — administrator report access

- Added an admin-only download route for the per-task verification comparison JSON.
- The route resolves the deterministic verification key from the task key, requires a website_intelligence task with persisted verification evidence, and serves only the report inside the WSI artifact root.
- The task evidence line now includes the report route for direct access from the engineering task record.
- Added regression coverage for administrator-only access, task-module scoping and private/no-store response headers.
- A source syntax correction was applied to the report URL concatenation before validation.
- All changes remain on the feature branch; CI and runtime verification are pending.

## Acceptance gates

- No manual natural-language requirement is required.
- A generic authorized URL can be entered; no OurTeacher-specific module assumptions.
- Existing target + in-scope URL -> real MySQL job created and Worker consumes it.
- New target -> explicit authorization first, then selected full job created automatically.
- Out-of-scope URL -> blocked; no automatic authorization expansion.
- Capture result includes observed page hierarchy, modules, links, controls, assets and quality diagnostics.
- Logged-in traversal remains within the explicitly authorized same-origin/path scope.
- OurTeacher and one unrelated authorized site both pass end-to-end.
- Do not mark any capability complete from source presence or unit tests alone; require deployed and runtime evidence.


## WSI-11 batch — cross-job screenshot visual comparison

- Added an administrator-only page for comparing screenshots from two separate successful capture jobs, including different authorized origins such as a reference site and a Zhixu target site.
- Both jobs must have screenshots enabled and explicit demo-data confirmation; only successfully captured PNG page artifacts are selectable.
- The administrator explicitly pairs the source and target page. Page-title similarity is not treated as proof of equivalence.
- Added side-by-side screenshot preview and an on-demand pixel-difference image with changed-pixel percentage and mean-delta response headers.
- Image reads use the existing artifact-root confinement helper; each page ID is checked against its owning job. Image size and pixel-count limits prevent unbounded processing.
- No database schema change, SQLite, screenshot mirroring, or automatic business action was introduced.
- Merged to main as da0d9330; PR validation passed, including source, MySQL schema, Windows, macOS/Linux, Chrome package and artifact verification. VPS deployment and real-site acceptance remain pending. Screenshots remain unavailable for real personal/student data.



## WSI-12/13 batch — feature-gap task loop and target-aware verification

- Cross-site feature comparison now produces deterministic, page/feature-level engineering tasks for missing headings, sections, navigation, controls, assets and modules; uncertain or missing page matches become manual mapping tasks.
- Comparison tasks retain both reference and target capture job keys, source URL, target URL, gap field, expected features and evidence. The result page can download or import them into the MySQL engineering task register.
- Deployment verification for these tasks is bound to the target capture job and target page URL, not the reference website. Missing target-page mapping or unconfirmed low-confidence page mapping blocks automatic verification.
- Verification reports compare the target page after deployment against the reference page's expected features and classify evidence as candidate_resolved, partially_resolved, still_missing or inconclusive.
- A candidate-resolved result does not change the engineering task to accepted; administrator review remains mandatory. Legacy single-site verification remains supported.
- Merged to main as a076cba4; CI passed with 465 tests, MySQL schema validation, Windows/macOS/Linux builds, Chrome packaging and artifact verification. VPS deployment and OurTeacher/second-site runtime acceptance remain pending.



## WSI-14/15 batch — verification report UI and final acceptance review

- Added an HTML verification report showing candidate resolution, expected/found/remaining features, source and target URLs, and target-baseline change summary; raw JSON download remains available.
- Added a final acceptance review report per reference/target job pair, aggregating imported engineering tasks, engineering states, verification states and per-task report links.
- Candidate-resolved remains distinct from accepted. The aggregate report only states accepted when every associated engineering task has been manually marked accepted and has acceptable verification evidence.
- Screenshots and visual comparison links appear only when both reference and verification jobs explicitly enable screenshots and confirm demo data.
- Merged to main via PR #145 as commit 9ba5918e; CI passed. VPS deployment and live OurTeacher/second-site acceptance remain pending.



## WSI-16 batch — authenticated-session lazy-load and asset coverage (2026-12-05)

- Unified one-page Chrome capture and persistent logged-in recursive capture on the same background wsiReadPage inventory implementation.
- Added bounded read-only window scrolling (maximum 8 steps and 12,000 px) to trigger lazy content; restores the user's original scroll position before returning.
- Added lazy asset candidates from data-src, data-original, data-lazy-src, data-srcset, responsive srcset, video posters and CSS background images.
- Retains dialog, tab, active panel and expanded-disclosure inventories; no business control is clicked, no form values are read, and no screenshot is saved.
- Persists scroll strategy, step positions, document heights, maximum scroll position, lazy candidate count and asset count through the existing MySQL page metadata allowlist; displays a concise diagnostic in the results view.
- Background crawl start/resume now require explicit authorization and demo-data confirmation and persist that consent with the local checkpoint. Existing target/path checks and server-side authorization checks remain mandatory.
- No schema change, no SQLite, no new table, and no third-party asset download; metadata only.
- CI passed in PR #148 (482 tests, MySQL 8, Windows/macOS/Linux builds, Chrome package and artifact verification). Authorized-browser runtime acceptance remains pending; real OurTeacher capture is not yet verified.


## WSI-17 batch — evidence-derived browser page understanding (2026-12-05)

- Added navigation landmark inventory and DOM hints for forms, tables, grids and article structures to the authenticated Chrome page extractor.
- Reused the same generic evidence engine as the public Worker to derive site-native content module labels, page archetypes, confidence and classification evidence.
- Module names are derived from observed page title, headings, semantic section headings and navigation labels; no OurTeacher-specific taxonomy is hard-coded.
- Added consistent asset_type metadata so image-rich page archetypes work for authenticated captures.
- Removed the superseded duplicate popup DOM extractor and legacy one-off session-crawl/upload message channel. Current-page and persistent crawl now use one shared background capture path.
- No new tables, schema migration, SQLite, business-action clicking, screenshots, credential export or third-party asset downloads.
- Merged to main in commit `bf7537369b713869d617947e724456998013a951`; main CI run #859 completed successfully. Authorized-browser runtime validation and real-site capture remain pending.


## WSI-18 batch — URL preflight and authorization-state clarity (2026-12-05)

- Renamed the misleading natural-language request panel to URL auto-recognition and capture plan.
- Added a visible preflight card showing origin, entry path, page limit, discovery depth, execution mode and authorization result.
- Distinguishes new origin, registered-but-expired/disabled origin, authorized path and out-of-scope path.
- Existing expired/disabled registrations are re-confirmed/reactivated instead of being mislabeled as new sites; no duplicate target is created.
- Never expands a registered path allowlist automatically; requires an explicit admin update.
- Sanitizes sensitive query parameters and URL fragments before retaining the plan; screenshots remain disabled.
- Preflight checks local URL and authorization metadata only; it does not fetch an unregistered site before authorization.
- PR #150 已 squash 合并至 main，merge commit `f7de4cc4e85762b6c0ab36172155ce1eb06a9c90`；PR 检查（源码、MySQL 8、回归测试及构建检查）全部通过。该批次仍需在生产管理后台进行 URL 预检交互验收；未授权站点不会被预先访问。


## WSI-19 batch — offscreen and lazy asset inventory (2026-12-05)

- Authenticated Chrome capture inventories up to 1,000 image, picture/source, video and audio nodes across the DOM, including offscreen and hidden lazy-load candidates.
- Each asset records visibility status and viewport intersection; existing source attribute, load status, srcset, poster and URL sanitization remain in place.
- CSS background image metadata is inspected across a bounded 1,200 body descendants, including offscreen sections.
- Metadata only: no third-party asset downloads, control clicks, synthetic events, or authorization-scope expansion.
- Regression coverage added; runtime acceptance still requires an authorized site with below-the-fold lazy media.


## WSI-20 batch — asset dimensions and provenance metadata (2026-12-05)

- Extend authenticated browser asset inventory with declared and intrinsic dimensions, lazy loading and decoding hints, and media type hints.
- Preserve source-attribute provenance, load status, visibility and viewport intersection so image variants and placeholders can be distinguished during asset review.
- Metadata only; no binary downloads, clicks, synthetic events or authorization expansion. Regression test added.
- Runtime acceptance remains pending against an authorized browser session.


## WSI-21 batch — dialog and disclosure state inventory (2026-12-05)

- Inventory visible and hidden dialog/modal/menu containers and native details disclosures, without activating controls.
- Record visibility, hidden/display state, framework state, expanded/open state, heading/label and control counts; bounded to 100 candidates.
- Closed states are not opened automatically. Regression coverage added. Authorized browser runtime acceptance pending.


## WSI-23 batch — page asset-to-DOM association (2026-12-05)

- Associate each observed image/video/audio/source element and CSS background with a bounded, page-local DOM path and nearest semantic container context.
- Record parent tag, role and nearby heading to help distinguish repeated images, decorative assets and pet/item media belonging to a section.
- DOM paths are positional hints for comparison, not stable cross-version IDs; heading/context and URL provenance remain separate evidence.
- Keep the existing 1,000 media-node and six-ancestor bounds. Metadata only: no downloads, clicks, form reads or authorization expansion.
- CI and authorized-browser runtime acceptance pending.


## WSI-22 batch — structural capture completeness scoring (2026-12-05)

- Score captured pages from observed title, headings, sections, links, text blocks, DOM elements, assets and body-text length; HTTP success or a title alone is insufficient.
- Persist weak pages as `capture_incomplete` and exclude them from usable-page counts. Preserve explicit pre-existing poor/incomplete quality findings.
- Keep the existing MySQL page table and metadata allowlist; no schema change or parallel quality subsystem.
- Added positive, negative and prior-finding-preservation regression tests.
- This batch requires CI and authorized-site runtime acceptance before production use.


## WSI-24 batch — semantic asset comparison across sites (2026-12-05)

- Compare captured assets using asset type, alt label, nearest semantic heading and parent role; add context signatures for matching equivalent assets with different URLs or filenames.
- Exclude positional DOM paths from cross-site matching because they are page-local hints, not stable identifiers.
- Reuse the existing feature-gap comparison engine; no schema change or new table.
- Regression coverage added. Cross-site authorized-site acceptance remains pending.

## WSI-25 batch — asset context review UI (2026-12-05)

- Display asset type, intrinsic dimensions, load/visibility status, alt text, nearest semantic heading/role, bounded DOM path hint and source attribute in capture results.
- Keep review metadata-only; no asset preview, binary download or third-party asset copying.
- Regression coverage added. Production admin UI acceptance remains pending.


## WSI-26 batch — crawl frontier discovery audit (2026-12-05)

- Count discovered URL candidates by source (sitemap, navigation, safe interaction) and decision (queued, depth limit, page limit, invalid URL, duplicate, out of authorized scope).
- Include explicit max-page and max-depth limits in the manifest so administrators can distinguish undiscovered pages from pages intentionally excluded by limits.
- Never persist rejected URLs or query strings in the audit; keep counters only.
- Persist bounded counters in the existing atomic crawl checkpoint and restore them on resume, so interrupted crawls do not lose discovery history.
- Include the discovery audit in the downloadable capture report. No schema change.
- Add deterministic helper and checkpoint round-trip tests.
- CI and authorized-site runtime acceptance pending.


## WSI-27 batch — cycle-safe page hierarchy integrity (2026-12-05)

- Build page trees only from observed parent URLs with strictly decreasing crawl depth.
- Keep missing-parent, self-parent, same-level and cyclic/inconsistent links visible as detached roots instead of silently losing pages.
- Add relationship status per page and integrity counters (root, linked, missing parent, invalid parent order).
- Include integrity summary in the downloadable capture report; the results UI also preserves detached pages as standalone nodes and labels their relationship status. No schema change.
- Add regression coverage for cycles, missing parents, valid descendants and total node preservation.
- CI passed: 540 source tests, MySQL 8 schema, Chrome extension, Windows installer, macOS DMG, Linux AppImage and Windows/Chrome artifact verification. Authorized multi-site runtime acceptance remains pending.


## WSI-28 batch — dynamic interaction coverage accounting (2026-12-05)

- Aggregate safe/unsafe interaction candidates, attempted probes, captured states, failed probes, blocked external navigation and unattempted candidates.
- Publish bounded aggregate ratios in the manifest and downloadable capture report; do not persist control labels or user-entered content in the summary.
- Keep existing interaction allow/deny rules unchanged; this batch measures coverage rather than expanding actions.
- Add tests distinguishing safe candidates from attempted probes and successful state capture.
- CI and authorized-site runtime acceptance pending.


## WSI-29 batch — login-wall detection and authenticated-capture quality (2026-12-05)

- Detect login walls only with strong combined evidence: a visible password field plus an authentication route or authentication language.
- Mark such pages as `authentication_required`, not successful business-page captures; retain a clear remediation hint to sign in through the authorized browser and recapture.
- Publish aggregate login-wall counts/rates in the manifest and worker report; label affected pages explicitly in the results UI and review queue.
- Persist `authentication_required` as a distinct page status in MySQL (rather than coercing it to generic failure), count it in incomplete/review totals, and exclude it from usable fingerprints.
- Never read input values, cookies, local/session storage, passwords, OTPs or credential payloads; only inspect visible control type and bounded labels/headings.
- Add a dashboard counter for login-required pages alongside the per-page status and review queue.
- Add positive and negative tests to avoid classifying generic help pages or ordinary profile password controls as login walls.
- CI and authorized logged-in-site runtime acceptance pending.


## WSI-30 batch — generic SPA runtime diagnostics (2026-12-05)

- Inspect visible DOM and script URL hints to identify common framework evidence (React, Vue, Angular, Svelte, Ember) without requiring site-specific selectors.
- Detect application mount roots, hash-router links and common history/attribute-router route hints; unknown sites remain explicitly classified as unknown rather than guessed.
- Aggregate per-site framework, routing-mode, mount-root and client-route-link coverage into the manifest and downloadable report.
- Keep diagnostics read-only: no synthetic clicks, form submissions, credential access, storage reads or arbitrary page-script execution.
- Add regression coverage for mixed React/Vue/unknown sites and summary aggregation.
- CI and authorized multi-site runtime acceptance pending.

- Results page now shows per-page framework evidence, routing-mode classification, app-mount detection and route-hint counts so operators can inspect unknown/mixed framework cases rather than relying only on site-wide totals.


## WSI-31 batch — asset-to-component relationship inventory (2026-12-05)

- Associate image, SVG, background, lazy-loaded, srcset, media and document resource references with their nearest semantic page component (section/article/navigation/landmark).
- Preserve multiple component references when the same resource is reused in multiple page areas.
- Add per-page and site-wide component association summaries with linked/unlinked asset counts, association rate and component-level asset usage.
- Extend both Playwright capture and authorized Chrome-session capture; persist bounded per-page summaries in MySQL metadata and include aggregate results in the capture report.
- Add result-page visibility and regression tests for multi-page/multi-component reuse.
- CI and authorized live-site acceptance pending.

- Browser-extension submissions now recompute and persist the same per-page asset/component summary server-side after URL allowlist validation; the extension cannot supply trusted summary counters.
- Capture-report totals now classify `authentication_required` pages as incomplete/review-required rather than failed, keeping login-gated pages distinct from runtime failures.


## WSI-32 batch — component-aware asset gap tasks (2026-12-05)

- Feature comparison now includes asset-to-component evidence (component type, label, heading and asset/component context), not only global asset types or alt text.
- Missing component placement becomes a reviewable asset-gap task with explicit acceptance criteria to verify the resource appears in the correct page region.
- Asset licensing/original-substitute review remains mandatory; comparison does not copy or deploy third-party resources.
- Add regression tests for component-aware feature values and generated acceptance criteria.
- CI passed: 542 source tests, MySQL 8 schema, Chrome extension, Windows installer, macOS DMG, Linux AppImage and Windows/Chrome artifact verification. Cross-site live verification remains pending; production deployment was skipped.


## WSI-32 batch — structured component evidence in feature-gap tasks (2026-12-05)

- Cross-site feature comparison now returns structured source/target/missing asset-component evidence (asset type, component type, label/heading and reference counts) without exposing asset URLs.
- Generated asset-gap tasks retain the structured component evidence so engineering review can identify the exact missing page region, not only a text token.
- Browser-extension component boundaries now include main/header/footer/navigation/aside/tab/list/group landmarks for parity with Playwright capture.
- Add tests for source/target component comparison and evidence propagation into task payloads.
- CI passed: 542 source tests, MySQL 8 schema, Chrome extension, Windows installer, macOS DMG, Linux AppImage and Windows/Chrome artifact verification. End-to-end comparison acceptance on two authorized live sites remains pending.


## WSI-33 batch — component-level asset re-verification (2026-12-05)

- Extend post-development verification reports with a dedicated component-asset evidence breakdown.
- A matching asset type elsewhere on the page no longer satisfies a missing component placement; the expected asset/component context must be observed in the fresh target capture.
- Preserve candidate-resolved / partially-resolved / still-missing / inconclusive states and keep administrator acceptance mandatory.
- Add regression coverage for correct-region resolution versus wrong-region false positives.
- CI and authorized two-site end-to-end verification pending.


## WSI-34 batch — asset placement in version-difference detection (2026-12-05)

- Include semantic component placement in page fingerprints so moving an existing image from one page region to another is recognized as a page change.
- Version-difference reports now identify added and removed asset/component relationships without disclosing resource URLs.
- Keep asset-license and authorization constraints unchanged; this is metadata comparison only.
- Add regression coverage for the same image moving between two semantic components.
- CI and live reference-site version-change acceptance pending.


## WSI-31 batch — visible asset/component relationship review (2026-12-05)

- Expose the existing semantic component references directly beside each asset in the capture results page.
- Show component label/heading, component type and reference count; explicitly mark assets without a reliable component association for manual review.
- Preserve existing per-page and site-wide association metrics; do not download or duplicate third-party media.
- Add template regression coverage for linked and unassociated asset presentation.
- CI and real-site visual acceptance pending.


## WSI-30 batch — preserve SPA hash-route crawl identity (2026-12-05)

- Preserve safe `#/route` and `#!/route` fragments as distinct crawl identities instead of collapsing all hash-routed pages to the same document URL.
- Continue removing ordinary in-page anchors so they do not create duplicate page captures.
- Strip sensitive query keys inside both the normal query string and hash-route query string.
- Keep origin and path-prefix authorization checks based on the underlying HTTP(S) document URL; hash routes do not expand host scope.
- Redact likely record IDs in persisted hash-route paths and retain route shape for page hierarchy and version comparison.
- Add tests for distinct hash routes, sensitive route parameters, redaction and ordinary anchors.
- CI and authorized SPA runtime acceptance pending.

- Preserve the original `!` marker for hashbang routers (`#!/route`) so the browser application receives its expected route syntax.


## WSI-36 batch — evidence-based next-capture planning (2026-12-05)

- Turn the existing crawl-frontier audit and page access/quality statuses into a bounded next-capture plan in the Worker quality report.
- Recommend normal authorized Chrome-session capture for login-required pages; incomplete-page recapture after reviewing quality reasons; selective retry only after diagnosing HTTP/runtime failures; and strict respect for robots rules.
- Use page-limit/depth-limit rejection counters and remaining queue length to suggest next-run limits within the existing 100-page / depth-5 system caps.
- Keep out-of-scope links as manual authorization review items. Never auto-expand origin/path allowlists, auto-retry, bypass robots/access controls or execute business actions.
- Load the validated report in the admin results route and display the evidence counts, recommendation priority and suggested next-run settings.
- Add worker-plan tests for mixed failures, clean captures, authorization/robots boundaries and system maximums, plus admin results UI contract coverage.
- No schema change, new table, external URL fetch or third-party asset download.
- CI and authorized live-site acceptance pending.


## WSI-24 batch — persistent administrator-confirmed page mapping (2026-12-06)

- Added a MySQL 8 page-mapping table linking one captured reference page to one captured target page within a specific pair of successful jobs.
- Added an administrator-only mapping review page that works without screenshots; it reads only captured page records already stored in MySQL and never contacts either website.
- Mapping writes validate that both page IDs belong to their respective jobs and are captured; a one-to-one unique constraint prevents a target page from being silently assigned to multiple source pages.
- Confirmed mappings are audited and take precedence over automatic path/title similarity during subsequent feature comparisons.
- Mapping confirmation does not override capture-quality checks: incomplete target pages remain needs_review and cannot be counted as implemented.
- Added MySQL 8 idempotent migration, regression coverage for manual mapping precedence and incomplete captures, and CI schema validation.
- This batch remains subject to PR CI, VPS migration/deployment, and authorized live-site acceptance.


## WSI-37 batch — authenticated Chrome SPA hash-route parity (2026-12-06)

- Align the logged-in Chrome extension crawler with the public crawler's SPA route identity rules: preserve safe `#/route` and `#!/route` paths as distinct pages, while dropping ordinary in-page anchors.
- Remove sensitive query parameters from both the document URL and hash-route query; reject likely numeric/UUID record-ID paths before they enter the extension's persistent crawl queue.
- Keep authorization checks bound to the registered HTTPS origin and server-provided path prefixes; this change does not add hosts, permissions, or crawl scope.
- Correct the admin installation instructions: the extension already supports authorized logged-in multi-page traversal (up to 20 pages / depth 3), resumable checkpoints and stop controls; it does not take screenshots.
- Wait for the expected tab URL to remain stable for 1.2 seconds after navigation before extracting page metadata; this handles same-document hash changes that do not trigger a fresh document-complete event. Reuse the same route-aware wait when restoring the original tab.
- Add executable Node-backed regression coverage for hash routes, hashbang routes, sensitive query redaction, ordinary anchors and record-ID rejection, plus source-contract coverage for route-settle ordering and admin-copy accuracy.
- No schema change, new permission, credential/storage access, screenshot capture, business-action clicking or third-party asset download.
- PR validation and authorized SPA live-site runtime acceptance remain pending.


## WSI-38 batch — explainable page-mapping suggestions (2026-12-06)

- The administrator page-mapping view now proposes up to three target-page candidates for each unmapped source page, reusing the same deterministic path/title scorer used by the comparison engine.
- Candidate rows show the reason (same path, same title, similar title) and confidence score; already occupied target pages and already mapped source pages are excluded.
- Suggestions are never auto-confirmed and never count toward implementation coverage until an administrator explicitly confirms a one-to-one mapping.
- Each confirmation uses the existing CSRF-protected mapping route, MySQL uniqueness constraints and audit record. Existing manual mapping remains available when no candidate is suitable.
- Regression coverage checks the shared scorer and the admin-only confirmation workflow. Live admin UI and database acceptance remain pending CI/deployment.


## WSI-39 batch — SPA route identity and settle correctness (2026-12-06)

- The authenticated extension now waits for the exact expected URL to remain stable for 1.2 seconds after the tab is complete, including same-document hash-route changes, before extracting page evidence.
- Backend browser-capture normalization now preserves only safe `#/route` and `#!/route` identities after the ordinary HTTPS origin/path authorization check. Ordinary anchors remain discarded.
- SPA route paths reject traversal, backslashes and likely record-ID segments; sensitive route query keys are removed. The crawl referrer uses the same safe route identity normalization.
- Cross-site page matching now treats distinct SPA hash routes as distinct page paths, while equivalent hash and hashbang route forms can match.
- Added source-contract regression coverage for stable-route waiting, backend route identity and SPA-aware page matching. Live authenticated SPA acceptance and final CI/deployment remain pending.


## WSI-40 batch — grouped recursive crawl result tree (2026-12-06)

- Added an administrator-only crawl-group page that reads persisted MySQL page records and reconstructs the recursive page tree from crawl group, sequence, depth and referrer metadata.
- Individual browser page captures remain separate one-page evidence jobs; the new view aggregates those records by the validated 32-character crawl group without changing existing job semantics or requiring a schema migration.
- Each tree entry links to its original capture result record. The page is read-only and does not revisit the reference site or widen authorization.
- Individual result pages expose a link to the complete crawl group when crawl lineage metadata is present.
- Added regression coverage for admin authorization, group scoping, hierarchy ordering and UI links. Live MySQL/admin acceptance remains pending.


## WSI-41 batch — explicit recursive capture stop control (2026-12-06)

- Added an explicit stop command to the extension background worker and popup UI.
- Manual stop marks the local crawl state as stopped, clears the recurring alarm and closes the hidden crawl tab; already submitted MySQL page evidence remains intact.
- Corrected popup copy to describe the authenticated recursive workflow rather than implying only current-page capture.
- Updated extension package version to 1.0.991 and added regression checks for stop messaging and UI presence.
- CI and browser runtime acceptance remain pending.
