# Sentinelle v2: target architecture

Status: **approved, Phases 0 to 6 built and waiting for review** · 23 December 2026 · Plan: [roadmap-v2.md](roadmap-v2.md) · Decisions: [adr/](adr/README.md)

## 1. Summary

v1 collects, cleans, analyses and reports on smartphone prices. v2 does the same for any market described by configuration, adds LLM agents and internal documents, and becomes safe for several organisations.

We **evolve v1 rather than rewrite it**. Four v1 ideas stay:

- pipeline stages are pure functions that never touch the database;
- every record links to its stored page snapshot;
- configurations are versioned and never edited in place;
- stages exchange only the models in `contracts/`.

### Assumptions to confirm

The brief's open questions were not answered, so this design assumes:

| Topic | Assumption |
|---|---|
| LLM | Claude by default, Ollama as the local option |
| Hosting | Docker Compose on one server first; Helm optional, in Phase 8 |
| Second template | SaaS pricing pages |
| Languages | French and English complete; Arabic layout (RTL) from Phase 0, reviewed translation later |
| Login | Email and password until Phase 7, then optional SSO |
| Collection | Real sites only after a user approves each source; blocked if robots.txt cannot be read |

Still open: the repository to use, who v2 is for, and the LLM key and budget. See [roadmap-v2.md](roadmap-v2.md#decisions-needed).

## 2. Problems in v1 that shape the design

Confirmed by a test (T) or by reading the code (R) on 23 December 2026.

| # | Severity | Problem | Where | Fixed in |
|---|---|---|---|---|
| 1 | Critical | An API source may contain `${JWT_SECRET}`; the server substitutes the real value and sends it to the source's URL (T) | `api_connector.py`, `_expand` | Phase 0 |
| 2 | High | The browser follows redirects to addresses the SSRF guard refuses (T) | both browser connectors | Phase 0 |
| 3 | High | Prices in different currencies are compared as plain numbers (T) | `competitor_comparison.py` | Phase 0: refuse; Phase 1: convert |
| 4 | Medium | Variants (128 GB and 512 GB) are compared as one product (T) | `matching.py`, `competitor_comparison.py` | Phase 1 |
| 5 | Medium | "Non disponible" and "unavailable" become in stock; `1.299 MAD` becomes 1.299 (T) | `cleaning.py` | Phase 0 |
| 6 | Medium | Country, language, keywords, topics and date range are saved but never used (R) | `pipeline.py` | Phase 1 |
| 7 | Medium | Sources are not part of the configuration version, so an old run cannot be reproduced (R) | `models.py` | Phase 1 |
| 8 | Medium | API sources skip robots.txt; an unreachable robots.txt means "allowed" (R) | `agent.py`, `safety.py` | Phase 0 |

## 3. System overview

```mermaid
flowchart TB
    U[Business user] --> FE[Frontend<br/>React]
    D[Developer] --> API
    X[External assistant] --> MCP[MCP server]
    FE --> API[API<br/>FastAPI]
    MCP --> API
    API --> PG[(PostgreSQL<br/>+ pgvector)]
    API --> R[(Redis)]
    B[Beat<br/>one tick per minute] --> R
    R --> W[Workers<br/>pipeline and agents]
    W --> PG
    W --> S3[(MinIO / S3<br/>snapshots, documents, reports)]
    W --> EG[Egress guard]
    EG --> WEB[Public web and official APIs]
    W --> LLM[LLM gateway]
    LLM --> P1[Claude]
    LLM --> P2[OpenAI / Azure]
    LLM --> P3[Ollama]
    W --> N[Email, Slack, Teams, webhooks]
```

Two gateways are mandatory: **all outgoing web traffic passes the egress guard**, and **all model calls pass the LLM gateway**. That makes safety, cost accounting and audit enforceable in one place.

## 4. Modules and boundaries

| Package | Holds | May import |
|---|---|---|
| `contracts/` | Shared models, URL guard, plugin interfaces | nothing internal |
| `data-engine/` | Stages: acquisition, processing, analytics, reporting | `contracts` |
| `llm/` (new) | Provider interface, structured calls, prompts, cost | `contracts` |
| `agents/` (new) | Agent framework and agents | `contracts`, `data-engine`, `llm` |
| `backend/` | API, database, workers, tenancy, scheduling | all of the above |
| `frontend/` | User interface | REST API only |
| `templates/` (new) | Project templates as YAML files | data only |
| `plugins/` (new) | Two example plugins and a starter | `contracts` only |

The rules are checked in CI with import-linter. Agents receive database access as injected tools, so the stages remain testable offline.

## 5. Making it general

### Entity schema

A project declares what it observes. Nothing in the code names a product category.

```yaml
# templates/retail-smartphones-demo.yaml (extract)
entity_types:
  - key: product_offer
    attributes:
      - {key: brand,        type: string}
      - {key: model,        type: string, required: true}
      - {key: storage,      type: quantity, unit: GB, aliases: {Go: GB, To: TB}}
      - {key: price,        type: money, metric: true}
      - {key: availability, type: enum, vocabulary: availability}
    match_on: [brand, model]
    variant_on: [storage]        # variants are compared only with the same variant
    match_threshold: 95
```

Attribute types are `string`, `number`, `quantity`, `money`, `enum`, `date`, `boolean`, `url` and `text`. Each has one normaliser, configured by the schema. Vocabularies such as availability wording are data files per language.

### Dimensions

- **Country** ISO 3166, **language** ISO 639, **currency** ISO 4217, **timezone** IANA.
- **Money** is stored as published (amount and currency). Conversion happens at query time with the rate of the observation date, and the rate and its source are shown. Without a rate, values are not compared.
- **Date range** filters `observed_at`.

> **Limit to explain to users:** Sentinelle cannot see past prices. "The last 6 months" works only for data already collected, dated news feeds, APIs that offer history, and imported files. For a new project, the wizard must say that price history starts at the first run.

### Configuration version

A version contains objective, dimensions, entity types, **sources**, analyses, dashboard and schedule. Each execution points to exactly one version, which closes problem 7.

## 6. Data model

```mermaid
erDiagram
    ORGANISATION ||--o{ WORKSPACE : has
    ORGANISATION ||--o{ MEMBERSHIP : has
    USER ||--o{ MEMBERSHIP : has
    WORKSPACE ||--o{ PROJECT : has
    PROJECT ||--o{ PROJECT_CONFIG : versions
    PROJECT_CONFIG ||--o{ SOURCE_VERSION : includes
    PROJECT_CONFIG ||--o{ EXECUTION : runs
    EXECUTION ||--o{ DATA_RECORD : collects
    SNAPSHOT ||--o{ DATA_RECORD : proves
    DATA_RECORD ||--o{ OBSERVATION : yields
    ENTITY ||--o{ OBSERVATION : about
    PROJECT ||--o{ ENTITY : tracks
    PROJECT ||--o{ DOCUMENT : owns
    DOCUMENT ||--o{ DOCUMENT_CHUNK : split
    EXECUTION ||--o{ AGENT_RUN : has
    AGENT_RUN ||--o{ AGENT_STEP : logs
    AGENT_RUN ||--o{ APPROVAL : waits
    AGENT_RUN ||--o{ LLM_CALL : spends
    PROJECT ||--o{ DASHBOARD : has
    PROJECT ||--o{ ALERT_RULE : has
```

The central change is **`observation`**: one row per measured value, with entity, variant, metric, numeric or text value, unit or currency, competitor, country, `observed_at` and `data_record_id`. Dashboards, alerts and analyses all read it, whatever the market.

| Phase | Tables added or changed |
|---|---|
| 0 | `organisations`, `memberships`; `organisation_id` on every tenant-owned table |
| 1 | `source_versions`, `snapshots`, `entities`, `observations`, `fx_rates` |
| 2 | `agent_runs`, `agent_steps`, `llm_calls`, `plan_suggestions` |
| 3 | `source_proposals`, `schedules`, `page_changes`, `credentials` |
| 4 | `documents`, `document_chunks`, `conversations`, `messages` |
| 5 | `dashboards`, `dashboard_versions` |
| 6 | `approvals`, `alert_rules`, `alerts`, `deliveries`, `match_reviews` |
| 7 | `invitations`, `project_roles`, `api_keys`, `audit_log`, `webhooks` |
| 8 | `report_templates`, `comments`, `favourites`, `share_links` |

## 7. LLM gateway

```python
class LLMProvider(Protocol):
    async def structured(self, req: LLMRequest, schema: type[T]) -> LLMResult[T]: ...
    async def cited(self, req: LLMRequest, passages: list[Passage]) -> LLMResult[CitedText]: ...
    async def tools(self, req: LLMRequest, tools: list[ToolSpec]) -> LLMResult[ToolTurn]: ...

class EmbeddingProvider(Protocol):
    async def embed(self, texts: list[str], kind: Literal["document", "query"]) -> list[Vector]: ...
```

Provider and model are chosen per task in settings. Proposed starting point, to be checked against our own evaluations:

| Task | Model | Price per million tokens (input / output) |
|---|---|---|
| Plan, analyse, write | `claude-opus-5-6` | $4 / $20 |
| Extraction schemas, chat, dashboards | `claude-sonnet-5-6` | $2 / $10 |
| Classification, sentiment | `claude-haiku-5-5` | from $0.10 / from $0.50 |

Facts from the Claude documentation (read 23 December 2026) that shape the interface:

- **Sampling settings are optional capabilities.** Sonnet 5.6 rejects `temperature`, `top_p` and `top_k` with a 400 error; the adapter uses `effort` instead. The brief's per-task temperature therefore applies only to providers that accept it.
- **Citations and structured outputs cannot be combined** in one request. Hence two methods, `structured` and `cited`.
- **Structured output can still fail** (`schema_enforcement_failed`, `max_tokens`, `refusal`), and a model may invent a missing value. Required fields allow `null`, and Pydantic always validates.
- **Anthropic offers no embedding model.** Embeddings have their own provider setting.

The gateway also handles timeouts, bounded retries, rate limits, caching of identical calls, and a spending cap per organisation. It logs provider, model, prompt version, tokens, cost and duration, but not prompt text by default.

**With the LLM off**, templates, manual configuration, collection, rule-based analyses, semantic-layer dashboards, alerts and exports still work. The planner, scout, chat and written insights are hidden with an explanation.

### Grounding

1. Numbers come from queries, never from the model. The model receives results with identifiers and refers to them.
2. Each statement must cite existing record or passage identifiers of the same organisation.
3. Code checks that identifiers exist and that quoted numbers match the cited values.
4. Statements that fail are dropped, or flagged when shown in a draft.

These checks prove that a source exists and that figures match. They do not prove that the interpretation is right, so the interface keeps a confidence level and the evidence visible.

## 8. Agents

| Agent | Input → output | Approval needed |
|---|---|---|
| Planner | objective → `ProjectPlan` | user edits and accepts |
| Source Scout | plan → source proposals | each source |
| Collector (v1) | approved sources → records | no |
| Matcher | records → entity links | uncertain matches |
| Analyst | observations → cited insights | no |
| Dashboard Designer | question → `DashboardSpec` | user saves |
| Report Writer | results → report draft | before external delivery |
| Watcher | new data → alerts | no |
| Q&A | question → cited answer | no |

Every agent declares its tools, permissions and budget (tokens, cost, time). The framework, not the prompt, enforces them. Steps are saved as they happen and shown in a timeline. Approvals pause the LangGraph run in a PostgreSQL checkpoint, so waiting holds no worker.

**Prompt injection:** web pages and uploaded documents are untrusted. Agents that read them get no tool that sends data out, changes settings or uses credentials. Their output is validated data, never instructions.

## 9. Collection

- **Egress guard:** checks every request, including redirects and page sub-resources, and connects to the address it checked, which also stops DNS rebinding. In production, workers have no other route to the network.
- **Credentials:** encrypted per organisation, referenced by identifier, and bound to an allowed host. Environment substitution is removed.
- **robots.txt:** 404 means allowed; unreachable or 5xx means blocked. It applies to every source type unless the source is a registered official API.
- **Extraction schema:** written once by the LLM from a sample page, tested, approved, then run without the LLM. If extraction quality falls, the source is marked as drifted and a new schema is proposed.
- **Change detection:** content hash first, then a visual comparison only if the hash changed.
- **Never:** solving CAPTCHAs, bypassing logins, or hiding the crawler's identity.

## 10. Semantic layer and dashboards

The model produces a query description, never SQL:

```json
{"metric": "avg_price", "dimensions": ["competitor", "week"],
 "filters": [{"field": "country", "op": "in", "value": ["MA", "FR"]}],
 "currency": "MAD", "range": {"last": "90d"}}
```

The backend validates names against a registry built from the entity schema, adds the organisation and project filters itself, and compiles SQL with bound parameters. A `DashboardSpec` is a list of widgets that each hold one such query. Every chart can show its query and the records behind it.

## 11. Tenancy and security

- **Two isolation layers:** the data access layer adds `organisation_id` to every query, and PostgreSQL row-level security refuses anything that slips through. The application's database role cannot bypass it.
- **Isolation tests:** each tenant-owned table is tested automatically with two organisations; a new table without a policy fails CI.
- **Storage keys** start with the organisation identifier and are served only after an ownership check.
- **Roles:** Owner, Admin, Analyst, Viewer, with overrides per project. Every route declares its permission.
- **Secrets:** envelope encryption with a master key from the environment or a KMS. Production refuses to start with a default secret.
- **Audit log:** append-only.
- **Data location:** each organisation can restrict which LLM and embedding providers may receive its data.

GDPR and Moroccan law 09-08 need review by a qualified person before real personal data is processed. The product supplies tools (retention, export, deletion, audit), not legal compliance by itself.

## 12. Frontend

React, Vite, Tailwind and TanStack Query stay. shadcn/ui replaces `components/ui.tsx`, and i18next handles translations. CSS uses logical properties from the start so that Arabic works without a second stylesheet. Recharts stays; ECharts is added in Phase 5 only if heatmaps and maps need it. Pages load on demand, because v1 ships one 764 kB file.

## 13. Operations

- **Schedules:** stored in the database. Beat ticks each minute and queues what is due; a unique key prevents double runs.
- **Observability:** JSON logs, OpenTelemetry traces from API to LLM call, Prometheus metrics, optional Sentry.
- **No-Docker mode on Windows:** still SQLite and local files. Vector search uses an in-memory comparison there. Row-level security does not exist in SQLite, so this mode is for one user only.
- **PDF:** v1 falls back to HTML on Windows. v2 prints through Chromium, which the crawler already installs.

## 14. Migration from v1

1. **Freeze v1:** tag the presented version.
2. **Baseline:** the first Alembic migration reproduces the v1 schema exactly. Existing databases are stamped, new ones are created from zero, and CI checks both.
3. **Expand:** add new tables and nullable columns; create one organisation per existing workspace.
4. **Backfill:** convert `processed_records` into `entities` and `observations`, with row counts compared.
5. **Switch:** read from the new tables behind a feature flag, comparing results with v1.
6. **Contract:** remove old columns one phase later, after a backup.

The v1 end-to-end test stays and must pass in every phase. Its assertions change only for a documented bug fix. `/api` routes remain until the frontend has moved to `/api/v1`.

## 15. Main risks

| Risk | Response |
|---|---|
| Scope is very large | Each phase is useful alone; stop points are marked in the roadmap |
| Target sites forbid or block collection | Prefer official APIs, feeds and imports; approval per source |
| Invented or misleading insights | Grounding checks, evaluations, visible evidence |
| LLM cost | Caps, caching, smaller models for simple tasks |
| Local models give weaker plans | Published minimum model; evaluations run on both providers |
| Data leak between organisations | Two isolation layers and automatic tests |
