# Income Forecast Tool: tuition collections forecast (v0.1)

A small, auditable tool for one accountant at one institution. Upload canonical-schema
CSV/XLSX exports, check validation and reconciliation, view 30/60/90-day, semester and
annual collection projections, and download one self-contained HTML report for leadership.

> **Status: v0.1 MVP. Synthetic data only.** Do not upload real student or institutional
> data. Not deployed. See `dispatch.md` for scope and approvals.

## What it does

1. **Upload** several `.csv`/`.xlsx` files plus as-of date, collection rate, optional payment
   delay and academic calendar. Then click **Generate forecast**.
2. **Validate** against the [canonical schema](docs/SCHEMA.md). Malformed files and conflicting
   duplicate IDs block the forecast with file/row/column errors. Exact repeats are ignored and counted.
3. **Model** charges, discounts/awards (not cash), cash receipts (student and external aid),
   refunds, receivables, credit balances and scheduled future payments, separately.
4. **Forecast** deterministic collections at 30/60/90 days and to explicit semester and
   academic-year end dates. Scheduled payments are capped at each account's receivable; nothing
   is invented where there is no schedule. See [how totals are calculated](docs/CALCULATIONS.md).
5. **Export** an offline HTML report: executive summary, horizon toggles (CSS only), reconciled
   summary, aggregated exceptions, assumptions and source file counts. It has no scripts, no
   external URLs and no account or transaction identifiers.

## Run locally (Python 3.12)

### macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python wsgi.py            # http://127.0.0.1:5000
```

### Windows (PowerShell)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1   # cmd.exe: .venv\Scripts\activate.bat
pip install -r requirements-dev.txt
python wsgi.py               # http://127.0.0.1:5000
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once,
or use the `cmd.exe` line. (`gunicorn` is installed for Render but does not run on Windows. Use
`python wsgi.py` locally.)

### Try it with the synthetic examples

On the landing page, download the three example files (SIS ledger CSV, payment portal XLSX,
financial aid CSV). Upload all three with **as-of 2026-10-15** and the **AY 2026-27** calendar.
At 100% and no delay you should see receivables **$45,500.00**, 90-day projection **$26,500.00**,
annual **$34,000.00**, and a set of deliberate exceptions. These match the totals worked by hand
in [docs/CALCULATIONS.md](docs/CALCULATIONS.md#4-synthetic-example-files-by-hand).

Regenerate the examples with `python scripts/make_examples.py`.

## Tests

```bash
python -m pytest -v
```

The tests cover money parsing and rounding, upload validation, calendar boundaries, engine edge
cases (overdue, delay, caps, credits, refunds, cross-source duplicates, award double counts),
order independence, randomized invariant checks, report and engine figure equality,
self-containment and absence of identifiers, plus Flask end-to-end upload-to-report tests.

## Endpoints

| Path | Purpose |
|---|---|
| `GET /` | Upload form, schema, template and example downloads |
| `POST /forecast` | Validate, calculate, show results and the report download link |
| `GET /template.csv` | Canonical header template |
| `GET /examples/<name>` | Synthetic example exports |
| `GET /healthz` | Health check `{"status": "ok"}` |

## Privacy and security (v0.1)

* **Stateless.** Uploads are read into memory (temp-file spooling is disabled) for one request, then
  discarded. No database, sessions, cookies, analytics or external calls. Upload contents are not logged.
* The report is delivered as a `data:` link on the results page. It is never stored server-side.
* App pages send a strict Content-Security-Policy, `nosniff`, `no-referrer`, `DENY` framing and
  `no-store` on results. The report carries `default-src 'none'`, so it cannot load anything.
* XLSX is parsed with openpyxl in read-only mode with `defusedxml`. Upload size is capped at 10 MB
  in total, 20 files and 100,000 rows per file.
* **Limitations:** no authentication (do not expose publicly with real data); a hosting provider's
  access logs would record request paths and IPs; the on-screen results page shows source
  transaction IDs in exception details (not in the report); CSV must be UTF-8 and comma-delimited;
  USD only; one academic year per run.

## Deployment (prepared, not deployed)

`render.yaml` defines one Python web service (`gunicorn wsgi:app`, health check `/healthz`,
`autoDeploy: false`, free plan, Python 3.12.8). **No Render service has been created.** Deploying
requires explicit operator approval.

## Layout

```
forecast_tool/
  money.py        Decimal parsing, rounding (HALF_UP), formatting
  schema.py       canonical columns, record types, categories, statuses
  calendars.py    explicit term / academic-year boundaries (example presets + custom)
  ingest.py       CSV/XLSX reading, validation, de-duplication, conflict detection
  engine.py       pure forecast engine + reconciliation invariants
  report.py       standalone HTML report renderer
  web.py          Flask app (stateless)
  templates/      Jinja2 templates (report.html is the offline report)
  static/         CSS, synthetic example exports
docs/             SCHEMA.md, CALCULATIONS.md
scripts/          make_examples.py
tests/            pytest suite
wsgi.py           entry point
render.yaml       Render blueprint (not deployed)
```

Icons are inline SVGs adapted from [Lucide](https://lucide.dev) (ISC license; notice in
`forecast_tool/templates/_icons.html`).
