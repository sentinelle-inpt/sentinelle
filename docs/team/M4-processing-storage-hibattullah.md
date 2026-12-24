# M4 — Data Processing & Storage · Hibattullah

**Mission:** store the raw evidence safely, then turn raw records (text as found, written differently by each
site) into clean, comparable records, and measure how good the data is. Every processed record keeps its `raw_record_id`.

## You own

| File | What it does |
|---|---|
| `data-engine/data_engine/common/storage.py` | Object storage: `LocalStorage` (folder) or `MinioStorage` (S3 API), chosen by `STORAGE_BACKEND`; snapshots, screenshots, reports |
| `data-engine/data_engine/processing/pipeline.py` | `process_records()`: maps raw fields, cleans, matches, deduplicates, builds the `QualityReport` |
| `processing/cleaning.py` | Prices (`"8 999 MAD"`, `"8 950 DH"`, `"1.299,00 €"`, `"£51.77"` → numbers), currency, availability (FR/EN), storage size, text |
| `processing/matching.py` | One canonical name per product with rapidfuzz; `iPhone 17` and `iPhone 17 Pro` stay apart |
| `processing/nlp.py` | Language (lingua-py, with a fallback) and keywords (used by Houdaifa's trend detection) |
| `data-engine/tests/test_processing.py` | 16 tests on all of the above |

In the database (Hanaa's models), your output lands in `processed_records` and `executions.quality`; MinIO keeps the files.

## Run and test your part alone

```powershell
.\.venv\Scripts\activate
python -m pytest -q data-engine\tests\test_processing.py      # no browser, ~1 s
```
MinIO console with Docker: http://localhost:9001 (`minioadmin` / `minioadmin`) → bucket `sentinelle` → `raw/<execution>/…`.

## Before Thursday (must)

- [ ] Push your part **first** among the stages (step 1): Morad's acquisition needs your storage module.
- [ ] Open the MinIO console after a demo run and find the snapshot and screenshot of one record; you show this on Thursday.
- [ ] Add 3 real price strings from the practice sites to the `parse_price` test (e.g. `"£51.77"`), run the tests.
- [ ] Be able to explain: raw vs processed, why nothing is dropped silently, how matching decides two names are the same product, what the completeness figures mean.

## After Thursday (backlog)

- Reference catalogue of canonical models in the project configuration (`"Galxy S26"` → `"Samsung Galaxy S26"`).
- Matching threshold study on real sources (false merges / misses), written up in `docs/`.
- Arabic detection and right-to-left text; fuzzy duplicates within one source; outlier price warnings; promotions (`"8 999 → 7 999"`).

## In the demo (≈1.5 min)

Data Explorer: raw vs processed for the same product (three spellings → one name), completeness cards, the warning
about SoukPhone's missing price, one screenshot. Then MinIO: "every value has its page stored here".
