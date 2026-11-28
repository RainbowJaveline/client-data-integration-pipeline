# Client Data Integration Pipeline

A small data pipeline that takes messy order exports (CSV and JSON), cleans and validates them, and loads them into SQLite. It is built around one rule:

> **Every input row ends up in exactly one place: the database, or the errors log with a reason. Never lost, never a crash.**

Built as a Forward Deployed Engineer portfolio project.

## 1. Client problem

A D2C brand sells on Amazon, Flipkart and Blinkit. Each platform exports orders differently, and an analyst spent two days a week cleaning them by hand (and still double-counted revenue). The exports contain:

- Dates in five or more formats, plus invalid dates (`15/03/2026`, `Mar 15, 2026`, `15.03.26`, `soon`)
- Duplicate orders from retried exports
- Missing values (no SKU, blank date)
- Prices written as text (`"₹1,299"`)
- Rows with the wrong number of columns

The client needs a clean database, an API to read it, and a clear view of everything that was rejected and why.

## 2. My solution

```
Client file (CSV or JSON)
        |
   POST /upload
        |
   Reader --> Clean --> Validate --> Dedupe --> Load (SQLite, one transaction)
                           |            |
                           v            v
                     errors table (row number, field, type, raw value, message)

GET /records  -> clean data
GET /errors   -> what was rejected and why
```

**Key decisions**

| Decision | Choice | Why |
|---|---|---|
| Fix or reject | Fix only what is unambiguous | Whitespace, casing and date formats are fixed. A missing SKU would need a guess, so the row is rejected and logged. |
| Parsing | Plain Python (`csv`, `json`) | Row-level control: row numbers, per-field errors, one bad row never stops the batch. |
| Dedupe key | `order_id` + `sku` | One order can contain several line items. |
| Load strategy | Upsert in a single transaction | Re-uploading a file is safe, and a crash leaves no half-loaded data. |
| Failure levels | File-level raises (HTTP 400), row-level is logged | A broken file is rejected loudly. A broken row is expected in messy data. |
| Ambiguous dates | Day-first (`03/04/2026` = 3 April) | Documented assumption. Would be configurable per client in production. |
| Database | SQLite, all SQL in `db.py` | Zero setup. Swapping to Postgres only touches one file. |

**Structure**

```
app/
  main.py        FastAPI routes (no business logic)
  db.py          connection, schema, transaction handling
  readers.py     CSV / JSON text -> uniform list of rows
  cleaning.py    one cleaner per field, raises on bad input
  pipeline.py    clean, validate, dedupe, then save
sample_data/     messy_orders.csv, messy_orders.json
tests/           unit tests and end-to-end upload tests
```

## 3. How to run it

Requires Python 3.11 or later.

```bash
git clone https://github.com/<RainbowJaveline>/<client-data-integration-pipeline>.git
cd <client-data-integration-pipeline>
python -m venv venv

# Windows PowerShell
venv\Scripts\Activate.ps1
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs for the interactive API page.

Upload the sample file (on Windows PowerShell use `curl.exe`):

```bash
curl -F "file=@sample_data/messy_orders.csv" http://localhost:8000/upload
```

Output:

```json
{"upload_id":1,"total":12,"loaded":6,"rejected":5,"duplicates":1}
```

Read the results:

```bash
curl "http://localhost:8000/records?limit=3"
curl "http://localhost:8000/errors?upload_id=1"
```

Run the tests:

```bash
pytest
```

## 4. API

| Endpoint | Purpose | Notes |
|---|---|---|
| `POST /upload` | Upload a `.csv` or `.json` file | Returns `upload_id`, `total`, `loaded`, `rejected`, `duplicates`. Returns 400 for an unsupported type, empty file, invalid JSON, missing required columns or non-UTF-8 text. |
| `GET /records` | List clean records | `limit` (1 to 500), `offset`, optional `platform` and `city` filters. |
| `GET /errors` | List rejected rows | Optional `upload_id` filter. Each entry has row number, field, error type, raw value and message. |

## 5. Sample results

`sample_data/messy_orders.csv` has 12 rows. **Total 12 = loaded 6 + rejected 5 + duplicates 1.**

| # | What it tests | Outcome |
|---|---|---|
| 1 | Clean row, currency text `"₹1,299"` | Loaded, price 1299.0 |
| 2 | Day-first date, lowercase SKU, trailing space in platform | Loaded as `2026-03-15`, `SKU-12`, `Flipkart` |
| 3 | Month-name date `Mar 15, 2026` | Loaded |
| 4 | Two-digit year `15.03.26` | Loaded as `2026-03-15` |
| 5 | Date is `soon` | Rejected, `invalid_format` |
| 6 | Price is `abc` | Rejected, `invalid_format` |
| 7 | Missing SKU | Rejected, `missing_required` |
| 8 | Same `order_id` + `sku` as row 1 | Duplicate |
| 9 | Blank date | Loaded with NULL date |
| 10 | Only 3 columns | Rejected, `parse_error` |
| 11 | Negative quantity | Rejected, `invalid_format` |
| 12 | Same `order_id` as row 1, different SKU | Loaded (an order can have several line items) |

Rejected rows are counted once per row, but a row with two bad fields logs two error entries. That is why the CSV produces 6 error entries for 5 rejected rows and 1 duplicate.

`sample_data/messy_orders.json` has 4 items: 2 loaded, 2 rejected (one has no SKU, one is not an object).

## 6. Tests

22 tests, one command (`pytest`):

- **Unit tests** for every cleaning rule (date formats, currency text, `nan` prices, required fields)
- **Exact counts** for the CSV and JSON samples
- **Idempotency:** uploading the same file twice still leaves 6 records
- **Error content:** field, error type, raw value and message are asserted, not just counts
- **Atomicity:** a forced failure after the records are inserted leaves zero records behind
- **Bad files:** wrong extension, invalid JSON and an empty file all return 400

## 7. Design notes and what I would do next

- **Idempotent load:** `UNIQUE (order_id, sku)` plus `ON CONFLICT DO UPDATE`. Within one file the first occurrence wins. Across files the newest upload updates the row.
- **Atomic load:** the upload summary, records and errors are written in one transaction. Any exception rolls everything back.
- **Next steps:**
  - Postgres for concurrent writers (the SQL is isolated in `db.py`)
  - Per-client configuration for date formats, column mappings and required fields
  - Stream large files and process them in a background job with chunked bulk inserts
  - A review UI for rejected rows
  - Authentication, and masking of personal data in `/errors`
  - Track inserted vs updated counts on re-upload (currently "loaded" means "written")
  - Schema migrations (Alembic) instead of `CREATE TABLE IF NOT EXISTS`