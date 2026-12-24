# Interfaces between the parts

Every part depends on the others **only** through the models in `contracts/sentinelle_contracts/`.
As long as a function keeps its signature and returns the agreed model, its owner can change anything inside it.

| From → To | Function (owner) | Input | Output |
|---|---|---|---|
| Backend → Acquisition | `data_engine.acquisition.run_acquisition()` (P3) | `list[SourceSpec]`, execution ids, `Storage` | `AcquisitionOutput(tasks: list[TaskOutcome], records: list[ExtractedRecord], log)` |
| Backend → Processing | `data_engine.processing.process_records()` (P4) | `list[ExtractedRecord]`, default currency | `ProcessingOutput(records: list[ProcessedRecord], quality: QualityReport)` |
| Backend → Analytics | `data_engine.analytics.run_analyses()` (P5) | `list[ProcessedRecord]`, `AnalysisSettings`, previous execution's records | `list[AnalysisResult]` |
| Backend → Reporting | `data_engine.reporting.render_pdf()`, `render_csv()` (P5) | results, quality, tasks / processed records | `bytes` (+ `"pdf"` or `"html"`) |
| Frontend → Backend | REST API (P1), types generated into `frontend/src/api/schema.d.ts` | JSON | JSON |

The glue that loads from the database, calls these functions and saves the outputs is
`backend/app/pipeline.py` (P1). **The data-engine never touches the database**, so each stage can be tested offline.

## Rules

1. Adding an optional field to a contract model: OK, one PR, reviewers = users of that model.
2. Renaming or removing a field, or changing its meaning: announce it in the team chat first, update every user in the same PR.
3. Backend API change: P1 runs `npm run gen:api` (backend running) or `npm run gen:api:file` after exporting `openapi.json`, and commits the new `schema.d.ts` so the frontend build shows what breaks.
4. A stage never raises for one bad source or record: it marks it (`failed`, `partial`, a quality warning) and continues. The execution decides the final status.

## Execution sequence

```mermaid
sequenceDiagram
    actor U as Analyst
    participant F as Frontend (P2)
    participant B as Backend (P1)
    participant Q as Celery/Redis
    participant A as Acquisition (P3)
    participant P as Processing (P4)
    participant N as Analytics+Reporting (P5)
    U->>F: Launch execution
    F->>B: POST /api/projects/{id}/executions
    B->>B: validate configuration (R-06)
    B-->>F: 202 Accepted + execution id
    B->>Q: chain(acquire, process, analyse, report)
    Q->>A: SourceSpec list
    A-->>Q: tasks + ExtractedRecords (snapshots in MinIO)
    Q->>P: ExtractedRecords
    P-->>Q: ProcessedRecords + QualityReport
    Q->>N: ProcessedRecords (+ previous run)
    N-->>Q: AnalysisResults, PDF, CSV
    loop every 2 s while running
        F->>B: GET /api/executions/{id}
    end
    U->>F: Analysis / Reports tabs
```
