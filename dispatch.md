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
