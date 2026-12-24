# P4 — Processing and data quality

**Mission:** turn raw records (text as found, written differently by each site) into clean, comparable records,
and measure how good the data is. Every processed record keeps its `raw_record_id`.

## You own

| File | What it does |
|---|---|
| `data-engine/data_engine/processing/pipeline.py` | `process_records()`: maps raw fields, cleans, matches, deduplicates, builds the `QualityReport` |
| `processing/cleaning.py` | Prices (`"8 999 MAD"`, `"8 950 DH"`, `"1.299,00 €"`, `"£51.77"` → numbers), currency, availability in FR/EN, storage, text |
| `processing/matching.py` | Same product, different spellings → one canonical name with rapidfuzz; `iPhone 17` and `iPhone 17 Pro` stay apart |
| `processing/nlp.py` | Language (lingua-py, fallback heuristic) and keywords |
| `data-engine/tests/test_processing.py` | 16 tests on all of the above |
| Data Explorer fields (with P2) | The quality indicators and warnings shown on screen come from your `QualityReport` |

## Run and test your part alone

```powershell
.\.venv\Scripts\activate
python -m pytest -q data-engine\tests\test_processing.py      # no browser, < 2 s
```

## Your tasks

- [ ] **Reference catalogue:** an optional list of canonical models in the project configuration (e.g. `"Samsung Galaxy S26"`) that matching snaps to first; unmatched names keep the fuzzy grouping. *Done when:* a test shows a misspelled name (`"Galxy S26"`) mapped to the catalogue entry.
- [ ] **Matching threshold study:** run the matcher on the real sources from P3, list false merges and misses, tune `MATCH_THRESHOLD`, and write the result (a small table) in `docs/`. This is a good slide.
- [ ] **Arabic support:** language detection for `ar`, keep right-to-left text intact, add a test.
- [ ] **Fuzzy duplicates within a source** (same item listed twice with small differences): flag them, count them in `duplicates_removed`.
- [ ] **More quality indicators:** share of records with a usable price per competitor; outlier prices (e.g. > 3× the median for the same model) as warnings.
- [ ] Price ranges (`"from 3 999 MAD"`) and promotions (`"8 999 → 7 999"`): keep the current price, store the old one in `attributes`.

## Rules

- Never drop a record silently: mark it (duplicate, missing price) and say so in `QualityReport.warnings`.
- Every rule you add gets a parametrized test with real examples from the sites.

## AI agents that help you

- **Copilot / Claude Code** to draft regex and parsing edge cases, then *you* add the test cases from real pages.
- Ask the assistant to "find inputs that break `parse_price`": then turn each into a test.

## In the demo (≈1.5 min)

Data Explorer: raw vs processed for the same product (three spellings → one name), the completeness cards
(price 91 %), the warning about SoukPhone's missing price. One sentence: "nothing is invented, gaps are reported".
