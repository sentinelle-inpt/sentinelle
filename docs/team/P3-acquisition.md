# P3 — Acquisition: crawling and scraping agent, lawful collection

**Mission:** collect public information from each project's sources, safely and traceably, and hand
`ExtractedRecord`s to processing. Nothing is cleaned here: values stay exactly as found.

## You own

| File | What it does |
|---|---|
| `data-engine/data_engine/acquisition/agent.py` | The 5-agent LangGraph workflow: Planner → Safety Guard → Collector → Validator (retry loop) → Handoff |
| `acquisition/safety.py` | robots.txt cache, per-domain rate limit, bot User-Agent; SSRF from `contracts` (check #2, before fetch) |
| `acquisition/connectors/crawl4ai_connector.py` | Pages through Crawl4AI (Playwright inside): JS rendering, CSS-schema extraction, screenshot |
| `acquisition/connectors/playwright_connector.py` | Plain Playwright fallback; the place for clicks, scrolling, "load more" |
| `acquisition/connectors/api_connector.py`, `rss_connector.py` | JSON APIs (GET, keys from `.env`) and RSS/Atom feeds |
| `acquisition/llm.py` | Optional: an LLM writes a site's CSS schema once (Gemini free tier / Ollama) |
| `data-engine/data_engine/common/storage.py` | Snapshots and screenshots → local folder or MinIO |
| `data-engine/mcp_server.py` | Exposes the agent to other AI agents (MCP) |
| `infrastructure/demo-sites/` | 3 fictional shops (static grid, **JavaScript-rendered**, table with a missing price), news feed, `robots.txt` |
| `data-engine/tests/test_acquisition.py` | Runs the agent on the demo shops: success, JS page, RSS, robots skip, SSRF block |

## Run and test your part alone

```powershell
.\.venv\Scripts\activate
python -m playwright install chromium          # once (or $env:BROWSER_CHANNEL="chrome")
python -m pytest -q data-engine\tests\test_acquisition.py
```

## Your tasks

- [ ] **Real sources:** pick 2–4 Moroccan retailers' smartphone listing pages. For each: read `robots.txt` and the terms, keep only public pages, write the CSS schema with Chrome DevTools (right-click a price → Inspect; test in the Console with `document.querySelectorAll("…").length`). Add them in a second seed project. *Done when:* one execution collects them and the report states the dataset's limits.
- [ ] **Practice sites as a safe fallback:** `books.toscrape.com`, `quotes.toscrape.com/js/`, `webscraper.io/test-sites`, built for scraping practice.
- [ ] **Pagination:** an optional `next_page_selector` + `max_pages` in the schema, followed by the Playwright connector, same domain only.
- [ ] **Article extraction** for news pages with Trafilatura (clean text instead of HTML), `record_type = news_article`.
- [ ] **Preview endpoint helper** for P2's "Test this schema" button: a function `preview(spec) -> first 3 items` that reuses the Collector without saving.
- [ ] Use the **LLM schema writer** on one new site and show the generated schema in the demo (`LLM_PROVIDER` in `.env`).

## Rules you enforce

- Never bypass logins, paywalls or CAPTCHAs. A site answering 403 is reported `failed`, never retried with tricks.
- `SSRF_ALLOW_HOSTS` is for the demo shops only; it stays empty in any real deployment.
- Social media only through official APIs (the `api` connector), never by scraping pages behind a login.

## AI agents that help you

- **Playwright MCP** to explore a site with an assistant and find stable selectors before writing a schema.
- **Crawl4AI's schema generator** (`llm.py`), then commit the generated schema so every later run is deterministic and free.

## In the demo (≈2 min)

The agent log during a run: Planner picks the connector, Safety Guard **blocks** the robots.txt page,
Collector renders the JavaScript shop (show that the page source has no products: `Ctrl+U`), Validator marks
SoukPhone `partial` because one price is missing. Then a screenshot from Data Explorer: the evidence.
