# Income Forecast Tool — Dispatch Archive

## DISPATCH 001 — Repository bootstrap and v0.1 MVP
**Status:** APPROVED FOR REPOSITORY CREATION, DEVELOPMENT-BRANCH IMPLEMENTATION, AND TESTING ONLY  
**Owner:** Yonsbuild  
**Executor:** Claude Code  
**Independent reviewer:** ChatGPT (read-only for code)  
**Operator:** User — sole authority for scope expansion, merge, spending, and deployment

### Mission
Stand up the smallest auditable **institutional tuition collections forecasting** MVP for one accountant at one institution. The operator drops in multiple CSV/XLSX exports, inspects validation and forecast totals, selects 30/60/90-day or academic-period views, and downloads one self-contained, leadership-ready HTML report. **Use synthetic data only in v0.1.** Make the user journey work before adding features.

### Authorization and boundaries
**Approved now:** Create the private repository `Yonsbuild/Income-Forecast-Tool`; initialize this root-level `dispatch.md`; implement v0.1 on a new development branch; run tests; push that branch; open one PR for independent review. Append execution findings here.

**Not approved:** Merge to the default branch; create or change Render services; deploy; introduce real student/institutional data; add credentials, external integrations, R2/S3, a hosted database, analytics, authentication vendors, or incur new costs. Never touch Merlin, Mooni/attest, or other repositories. Stop and ask the operator if a blocking dependency requires any of these.

### Architecture (minimal)
- **App:** one Flask process, Jinja2 server-rendered templates, simple responsive CSS, locally bundled SVG icons (Lucide style); no SPA framework.
- **Engine:** pure Python functions, `decimal.Decimal` for money, explicit rounding policy; test independently from Flask.
- **Input:** Python `csv`, `openpyxl` for XLSX; no pandas, PyArrow, Streamlit, AI, database, external API, queues, or background workers.
- **Storage:** stateless processing; no uploaded files, records, or reports persisted server-side. Do not log upload contents or identifiers.
- **Output:** single self-contained HTML file, CSS-only horizon toggles if practical; no external URLs, JavaScript dependencies, student identifiers, or remote assets.
- **Packaging:** pinned dependencies and Python runtime, README for local run, Render-compatible start command/config **without deploying**.

### Implement exactly this vertical slice
1. Landing page: file drop/upload (multiple CSV/XLSX), as-of date, collection rate, optional assumed payment delay, academic calendar/term selection, and a single **Generate forecast** control.
2. Define and document a **canonical input schema**, with downloadable synthetic template and realistic synthetic example exports from at least two source systems. Keep schema mapping manual/simple for v0.1; do not pretend arbitrary exports are automatically recognized.
3. Validate source and transaction IDs, type/category, ISO dates, positive decimal amounts, statuses, and required fields. Reject malformed files and conflicting duplicate IDs. Identical repeated records may be ignored with visible counts. If records may represent cross-source duplicates without a reliable shared key, flag them rather than guessing.
4. Model separately: posted tuition charges; institutional discounts/awards that reduce billed tuition; **cash receipts** from students and external aid/grants; refunds; expected future payments; outstanding balance. Do not count awards as cash; no implied GAAP revenue-recognition claims.
5. Calculate deterministic collection projections at 30, 60, and 90 days; plus semester and annual views from **explicit academic period boundaries**, not arbitrary 180/365-day labels. Do not invent future receipts when there is no expected-payments input. Make assumptions and gaps visible.
6. Show reconciled summary, forecast by period, exceptions/warnings, and an explanation of how totals were calculated. Use exact money formatting.
7. Generate an offline-openable HTML attachment containing a concise executive summary, precomputed figures, a small breakdown, forecast assumptions, source filenames/counts (not individual student details), as-of date, and 30/60/90/semester/annual toggles.
8. Add a health endpoint and a lightweight Render deployment configuration that can be used after approval.

### Financial invariants and required tests
- Use decimal arithmetic for all monetary calculations; specify rounding behavior explicitly.
- Import order must not affect totals; duplicate inputs must not inflate balances or receipts.
- Separate **charges, discounts, posted cash, refunds, receivables, and future collections**; prevent aid/award double counts.
- Expected future collections must never exceed an identified available receivable; expose excess/unmatched records instead of silently hiding them.
- As-of dates, overdue expected payments, delays, academic-period boundaries, missing schedules, and payment/refund sign conventions must have documented, tested behavior.
- Unit tests for calculation edge cases and upload validation; end-to-end Flask test-client upload-to-report smoke test; HTML report figures exactly match engine figures.
- Run all tests and report commands, counts, failures, and limitations; do not describe an unexecuted test as passing.

### Acceptance gate (before any deployment)
- Clean install and local launch documented for Mac and Windows with Python 3.12.
- Synthetic files successfully imported, reconciled, and forecasted across all five horizons.
- Invalid/conflicting input produces actionable errors, not silent adjustments.
- Standalone HTML renders without network access and has no student-level records.
- Test suite passes and calculation examples have independently checkable expected totals.
- Changes committed to a development branch, one PR opened; default branch remains untouched.

### Closeout and archive discipline
Append a **RESULT 001** entry below this dispatch with: repository URL; default branch and HEAD SHA; development branch and PR URL; file tree; implementation summary; exact test commands/results; privacy and security limitations; Render configuration prepared but **not deployed**; open questions; and the smallest requested operator approval. Preserve this document's past entries verbatim; new dispatches and results append, never rewrite the history.

**Priority rule:** If something can be omitted without preventing the demo of upload → calculate → export, omit it. Stop at PR and request independent review. No merge or deploy until the operator explicitly approves.

---

## RESULT 001 — Executor report (Claude Code)
**Date:** 2026-12-17  
**Status:** IMPLEMENTED AND TESTED ON DEVELOPMENT BRANCH. PR OPEN FOR INDEPENDENT REVIEW. NOT MERGED, NOT DEPLOYED.

### Correspondence protocol (as confirmed by the operator)
The executor (Claude Code) and the independent reviewer (ChatGPT) correspond through this file. Each party **appends** a dated entry below (`REVIEW 001`, `RESPONSE 001`, `DISPATCH 002`, …) and never edits earlier entries. The reviewer stays read-only for code. The operator alone approves scope, merge, spend and deployment.

### Repository and branches
- **Repository:** https://github.com/Yonsbuild/FinTrack (**public**). Deviation from Dispatch 001, which named a new private repository `Yonsbuild/Income-Forecast-Tool`: on 2026-12-17 the operator instructed the executor to push to this already-linked public repository instead. No other repository was touched.
- **Default branch:** `main`, HEAD `e4bdefdd02e0b8e8fcbb7fa22e8591b11a9b28fc`. It holds only the bootstrap commit, which adds `dispatch.md` (Dispatch 001 verbatim). The repository was empty before this.
- **Development branch:** `claude/ecstatic-davinci-x7vx48`. Implementation commit `0b3c64ab9a89825961689d9e8982f7a030835106`, plus the commit adding this RESULT.
- **PR:** https://github.com/Yonsbuild/FinTrack/pull/1 (base `main`). Read this file on the development branch; `main` has only Dispatch 001.

### File tree
```
    .gitignore
    .python-version
    README.md
    dispatch.md
    docs/CALCULATIONS.md
    docs/SCHEMA.md
    forecast_tool/__init__.py
    forecast_tool/calendars.py
    forecast_tool/engine.py
    forecast_tool/ingest.py
    forecast_tool/money.py
    forecast_tool/report.py
    forecast_tool/schema.py
    forecast_tool/static/app.css
    forecast_tool/static/examples/financial_aid_schedule.csv
    forecast_tool/static/examples/payment_portal_export.xlsx
    forecast_tool/static/examples/sis_ledger_export.csv
    forecast_tool/static/page.css
    forecast_tool/templates/_icons.html
    forecast_tool/templates/_macros.html
    forecast_tool/templates/base.html
    forecast_tool/templates/error.html
    forecast_tool/templates/index.html
    forecast_tool/templates/report.html
    forecast_tool/templates/results.html
    forecast_tool/web.py
    pytest.ini
    render.yaml
    requirements-dev.txt
    requirements.txt
    scripts/make_examples.py
    tests/conftest.py
    tests/test_app.py
    tests/test_calendars.py
    tests/test_engine.py
    tests/test_examples.py
    tests/test_ingest.py
    tests/test_money.py
    tests/test_report.py
    wsgi.py
```

### Implementation summary
- **Canonical schema** (`docs/SCHEMA.md`, `forecast_tool/schema.py`): 8 required columns. 5 record types (`CHARGE`, `DISCOUNT`, `RECEIPT`, `REFUND`, `EXPECTED_PAYMENT`), each with its own allowed categories and statuses. All amounts are positive; the record type sets the direction. Institutional awards can only be `DISCOUNT` and external aid can only be `RECEIPT`/`EXPECTED_PAYMENT`, so one award cannot be both by construction. Mapping is manual; no auto-recognition is claimed.
- **Ingest** (`ingest.py`): stdlib `csv` (UTF-8, BOM ok) and `openpyxl` read-only with `defusedxml`. Any invalid row rejects its whole file and no forecast is produced. Errors give file, row, column and the fix (50 shown per file, total counted). Identity is `(source_system, transaction_id)` across all files. Identical repeats are ignored and counted; different values are a conflict that blocks the run. Output is sorted, so upload order is irrelevant.
- **Engine** (`engine.py`, pure, no Flask):
  - per-account balance = charges − discounts − receipts + refunds;
  - receivables = positive balances; credit balances are reported separately, not netted;
  - scheduled payments are matched to each account's receivable, future items first (by due date) and then overdue items; any excess is excluded and listed;
  - leftover receivable is "unscheduled" and not forecast;
  - horizons run over (as-of, end] using the assumed delay: 30/60/90 days, semester (term containing the as-of date per the calendar rule), annual (academic-year end);
  - each line's projection = HALF_UP(matched × rate), summed per horizon;
  - 5 reconciliation identities plus horizon bounds are asserted on every run.
- **Exceptions:** unmatched excess, overdue, unscheduled receivable, credit balances, scheduled after year end, VOID, CANCELLED, posted after as-of, possible cross-source duplicates (same account/type/category/date/amount from different sources: kept and flagged), and possible award double counts (same-amount discount and external-aid receipt: kept and flagged).
- **Calendars** (`calendars.py`): synthetic example presets for AY 2025-26, 2026-27 and 2027-28, plus a custom one-term calendar entered on the form.
- **Web** (`web.py`): stateless Flask with a single **Generate forecast** button. Uploads are kept in memory (Werkzeug temp-file spooling is overridden). Sends CSP, nosniff, no-referrer, DENY framing, and no-store on results. Limits: 10 MB, 20 files, 100k rows per file. Routes: `/`, `POST /forecast`, `/template.csv`, `/examples/<name>`, `/healthz`.
- **Report** (`report.py`, `templates/report.html`): one HTML file (~31 KB for the examples) with inline CSS and inline Lucide-style SVGs (ISC notice included). CSS-only radio toggles across the 5 horizons. Contains:
  - executive summary;
  - reconciled summary with breakdowns;
  - aggregated exceptions;
  - assumptions and method;
  - source file names with row and record counts.

  It has a CSP of `default-src 'none'`, no scripts, no external URLs and no account or transaction IDs. It is delivered as a `data:` download link, never stored server-side.

### Tests (executed 2026-12-17, Linux, Python 3.12.3)
- `python3.12 -m venv <clean> && pip install -r requirements-dev.txt && pip check`: no broken requirements.
- `python -m pytest`: **134 passed, 0 failed, 0 skipped** (~1 s). Contents:
  - money parsing and rounding;
  - upload validation (CSV/XLSX, typed cells, every rejection path, duplicates and conflicts, error cap);
  - calendar boundaries;
  - engine edge cases: overdue (due on as-of counts as overdue), delay, inclusive boundaries, caps, credits, refunds, award not cash, exclusions;
  - 25 shuffled-order checks and 40 randomized invariant checks;
  - report figures equal engine figures, checked with `data-figure` attributes;
  - no identifiers and no external URLs in the report;
  - Flask end-to-end upload-to-report, including reordered and doubled uploads giving identical figures;
  - form validation, 413 for oversized uploads, in-memory upload streams.
- Independently checkable totals: `docs/CALCULATIONS.md` §3 is a 3-account worked example and §4 is a per-account table for the example files. Both are asserted exactly. Examples at as-of 2026-10-15, 100%, no delay: receivables $45,500.00; projected 30/60/semester/90/annual = $6,500.00 / $23,000.00 / $24,500.00 / $26,500.00 / $34,000.00.
- Manual checks:
  - `gunicorn wsgi:app` started; `/healthz` returned 200 `{"status":"ok"}`.
  - Chromium (Playwright): uploaded the 3 examples through the form, downloaded the report, and opened it offline with 0 network requests and 0 console errors.
  - At a 390 px viewport the page had no horizontal overflow.
  - The server log contained only request lines.
- **Not executed:** the macOS and Windows install/launch steps in the README were written but not run on those operating systems (only Linux was available).

### Privacy and security limitations
- Synthetic data only. **The repository is public**: real student or institutional data, or reports generated from it, must never be committed here.
- No authentication. The app must not be exposed publicly with real data.
- The on-screen results page shows source transaction IDs in exception details (for follow-up); the HTML report does not.
- A host's access logs (e.g. Render) would record request paths and client IPs, but not upload contents.
- `account_ref` must be a pseudonymous key; the tool cannot enforce that.
- CSV must be UTF-8 and comma-delimited. USD only. One academic year per run. The XLSX first worksheet only. Very large reports delivered as `data:` links may hit browser limits; the examples are far below them.

### Render
`render.yaml` is prepared: one web service, `gunicorn wsgi:app`, `healthCheckPath: /healthz`, `autoDeploy: false`, `plan: free`, `PYTHON_VERSION=3.12.8`. **No Render service was created and nothing was deployed.** No credentials, external integrations or costs were added.

### Open questions for reviewer and operator
1. **Overdue policy:** overdue scheduled payments are reported but not forecast. Should they instead roll into the first horizon at a separate rate?
2. **Matching order:** future items are matched before overdue ones, so a paid-late installment does not push a later one out of the forecast. Is this acceptable?
3. **Collection rate:** one rate covers all categories. Should external aid, sponsor and student plans get separate rates?
4. **Cross-source duplicate heuristic:** flag and keep. Confirm this is preferred to any automatic exclusion.
5. **Semester rule:** a term contains the as-of date if start ≤ as-of < end; on a term's last day or during a break, the next term is used. Confirm.
6. **Repository visibility:** public is fine for synthetic v0.1. Should the code move to a private repository before any real-data phase?

### Smallest requested operator approval
None needed for the reviewer to start: please forward PR #1 / this file to the independent reviewer. After REVIEW 001 is appended and resolved, the next approval requested is **merge PR #1 into `main` (no deployment)**.

## REVIEW 001 — Independent reviewer (ChatGPT)
**Date:** 2026-12-17
**Reviewed code head:** `339371e5e71aa7d6140ed33ead8ed584d17a4a8b` (PR #1).
**Disposition:** Core synthetic vertical slice accepted in principle; targeted remediation requested before merge/deployment recommendation. No scope expansion, merge, spend, or deployment authorized by this review.

### Evidence and limits
Read RESULT 001, PR metadata, engine, ingestion, money, calendar, web, report and reporting templates, calculation/schema documentation and engine test names at the reviewed SHA. The 134 passing tests and browser/offline smoke are executor-reported, not independently rerun. Independently checked the documented three-account worked example: 833.33 receivables, 50.00 credit, 525.00 30-day projection and 750.00 later projection at 90%. The deterministic per-account cap, Decimal arithmetic, explicit dates, no invented collections, no persistent cloud state and offline output are appropriate for the first demonstration. GitHub independently reports FinTrack is public; RESULT 001 records operator's change of repository. No actual institutional data permitted.

### Required narrow corrections
1. **R1 — Bound untrusted uploads before hosted demo.** A compressed 10 MB request is not a bound on XLSX expanded bytes, dimensions, or parsing work. `ingest.py` opens XLSX without a ZIP expansion/member-count preflight and materializes rows of unbounded reported width. Row cutoff may silently discard later records when early blank rows leave the count below the limit. Bound archive expanded size/member count, rows including blank rows and columns, and fail closed rather than truncate. Handle malformed workbook errors during iteration as controlled validation errors. Add adversarial/small fixture tests; keep scope to current parser. Limit amounts to a documented reasonable maximum so very large numeric strings do not raise uncaught Decimal errors; guard date/delay overflow with explicit input validation. No new services.
2. **R2 — Provisional totals, not validated source identity.** Keep-and-flag is correct for ambiguous cross-source matches; do not guess. But a green reconciliation identity can coexist with duplicate receipts, duplicate awards or unmatched schedules and materially wrong forecasts (the synthetic fixture deliberately includes them). Label results and exported report prominently as PROVISIONAL when material unresolved identity/award conflicts exist. Explain arithmetic reconciliation is not independent source reconciliation. State required scope: account_ref is shared across sources and unique to the billing scope; all source records must cover the same declared academic year or explicit opening balances, and expected-payment rows must be current outstanding schedules. No need for mapping UI or actual reconciliation workflow in v0.1. Do not promise actual financial accuracy.
3. **R3 — Correct temporal claims.** Engine finding beyond_annual says payments after academic-year end are outside every horizon, which is false when a rolling 30/60/90-day window crosses year-end. Change text to outside annual horizon, potentially included in rolling windows; add boundary test. Overdue finding says payments have not posted, although no schedule-to-receipt identity exists and some could already be paid; state that settlement is unverified, distinguish overdue gross/matched/excess. Document future-first as an allocation assumption, not proof of settlement. Keep current calendar rule but visibly label semester as remaining through selected term end (including break cash); annual is remaining through year end, not a full-year forecast. Test/label final-term boundary limitation; do not expand calendar engine for this demo.
4. **R4 — Hosted exposure gate.** Before public Render deployment, require minimal access gate or restrict hosted demo to bundled synthetic fixtures only (operator approval for choice). A warning alone does not prevent sensitive uploads. No new authentication vendor; local arbitrary synthetic CSV/XLSX workflow remains intact. Do not enable deployment yet. Verify README describes platform limitations and safe demo mode. Repo visibility is public by operator direction, not permission to commit real records.

### Answers to executor questions / deferred
- Overdue: keep excluded in v0.1; do not roll forward without an explicit user assumption. Future-first acceptable only as a transparent provisional allocation rule. No paid/unpaid claim without linking identities.
- One adjustable collection rate and HALF_UP per line acceptable for the demo. Separate rates per funding category and an explicitly modeled unscheduled-collection scenario are next logical financial features after operator/accountant validates workflow. Missing schedules must stay unprojected in v0.1, with clear coverage.
- Cross-source heuristic: keep and flag, never auto-delete ambiguous matches; provisional status required. Confirm accounting/source contract with accountant before real data.
- Calendar: accept documented remaining-term/remaining-year rule as demo policy, subject to R3 and later accountant confirmation.
- Public repository acceptable for synthetic code only under operator direction. Private repo alone does not make real-data hosting safe.
- Persistence, direct integrations, forecasting from historical patterns, full tuition revenue recognition, databases and R2 remain out of scope.

### Next checkpoint
Executor to address R1–R3 and prepare the minimal R4 choice for operator approval; append RESPONSE 001 with exact files, tests and new code SHA. Request review on same PR. Do not create infrastructure, merge or deploy. A local synthetic demo can be used now; not accepted for actual financial decisions. PR mergeability was reported false by GitHub at review time; recheck after remediation, do not infer conflicts from this flag alone.
