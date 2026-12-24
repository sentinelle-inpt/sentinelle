# M3 — Data Acquisition (crawling / scraping) · Morad Elhaimar

**Mission:** collect public information from each project's sources, safely and traceably, and hand
`ExtractedRecord`s to processing. Nothing is cleaned here: values stay exactly as found.

## You own

| File | What it does |
|---|---|
| `data-engine/data_engine/acquisition/agent.py` | The 5-agent LangGraph workflow: Planner → Safety Guard → Collector → Validator (retry loop) → Handoff |
| `acquisition/safety.py` | robots.txt cache, per-domain rate limit, bot User-Agent; SSRF from `contracts` (check #2, right before fetching) |
| `acquisition/connectors/firecrawl_connector.py` | Optional (`FIRECRAWL_API_KEY`): public pages through Firecrawl, and multi-page crawls with a `"crawl"` key in the extraction schema. Falls back to Crawl4AI |
| `acquisition/connectors/crawl4ai_connector.py` | Pages through Crawl4AI (Playwright inside): JavaScript rendering, CSS-schema extraction, screenshot |
| `acquisition/connectors/playwright_connector.py` | Plain Playwright fallback; the place for clicks, scrolling, "load more" |
| `acquisition/connectors/api_connector.py`, `rss_connector.py` | Official JSON APIs (GET, keys from `.env`) and RSS/Atom feeds |
| `acquisition/llm.py` | Optional: an LLM writes a site's CSS schema once (Gemini free tier or Ollama) |
| `data-engine/mcp_server.py` | Exposes the agent to other AI assistants through MCP |
| `infrastructure/demo-sites/` | 3 fictional shops (static grid, **JavaScript-rendered**, table with a missing price), an 8-article news feed, `robots.txt` |
| `data-engine/tests/test_acquisition.py` | Agent on the demo shops: static, JS page, RSS, robots.txt skip, SSRF block |

Snapshots and screenshots are saved through `data_engine/common/storage.py` (owned by Hibattullah, M4).

## Run and test your part alone

```powershell
.\.venv\Scripts\activate
python -m playwright install chromium            # once (or $env:BROWSER_CHANNEL="chrome")
python -m pytest -q data-engine\tests\test_acquisition.py
```

## Before Thursday (must)

- [ ] Push your part (step 2), after Hibattullah's storage is merged.
- [ ] Run the agent once on the **practice sites** (`books.toscrape.com`, `quotes.toscrape.com/js/`, `webscraper.io/test-sites`): add them as a second project in the app, and keep the run as a backup example of real web scraping.
- [ ] Prepare the "`Ctrl+U` on the JavaScript shop" moment: the page source has no products, the agent still extracts 4.
- [ ] Be able to explain: each of the 5 agents, why SSRF is checked twice, why the API connector skips robots.txt but not SSRF, what happens when a selector breaks (`partial`, "0 items extracted").

## After Thursday (backlog)

- 2–4 real Moroccan retailers, only after reading their terms and robots.txt; schemas written with DevTools or the LLM writer.
- Pagination (`next_page_selector`, `max_pages`, same domain only); Trafilatura for clean article text.
- A `preview(spec)` helper returning the first 3 items, for M2's "Test this schema" button.

## Rules you enforce

Never bypass logins, paywalls or CAPTCHAs. A site answering 403 is reported `failed`, never retried with tricks.
`SSRF_ALLOW_HOSTS` is for the demo shops only. Social media only through official APIs.

## In the demo (≈2 min)

During the live execution: the agent log (Planner picks the connector, Safety Guard **blocks** the robots.txt page,
Collector renders the JavaScript shop, Validator marks SoukPhone `partial`). Then `Ctrl+U` on `atlasmobile.html`.
