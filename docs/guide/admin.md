# Administration

## Settings

Copy `.env.example` to `.env`. Each variable is explained there. With `APP_ENV=production` the application refuses to start if the login secret is an example value, the database is SQLite, tasks run inside the API, or a private host is allowed.

!!! warning
    Sentinelle is not ready for the open internet: there is no HTTPS proxy, login throttling or backup yet. They are planned for Phases 7 and 8.

## Two database roles

| Role | Used by | Rights |
|---|---|---|
| `sentinelle` | the `migrate` step only | owns the tables |
| `sentinelle_app` | API and workers | reads and writes rows, subject to row-level security |

If the API connects with the owner role, row-level security does not apply to it. Production refuses to start in that case; development logs a warning.

## Upgrade a version 1 database

Try it on a copy first.

1. Back up: `docker exec sentinelle-postgres-1 pg_dump -U sentinelle -Fc sentinelle > v1.dump`
2. Start only the new database: `docker compose up -d --wait postgres`
3. Restore: `docker compose exec -T postgres pg_restore -U sentinelle -d sentinelle --no-owner < v1.dump`
4. Migrate: `docker compose run --rm migrate`

In PowerShell, `<` and `>` damage binary files: run steps 1 and 3 in Git Bash. The database must be empty before step 3.

Each v1 workspace becomes an organisation with the same members. Screenshots, page copies and reports live in object storage and must be copied separately.

## Switch the AI on

Everything except plan proposals works without AI. To switch it on, set `LLM_DEFAULT` in `.env` and restart with `docker compose up -d`.

| `LLM_DEFAULT` | Also needed | Where the text goes |
|---|---|---|
| `anthropic` | `ANTHROPIC_API_KEY` | Anthropic |
| `gemini` | `GEMINI_API_KEY`. Uses Gemini 3.8 Flash, which works with a free key (small quota). `gemini/<model>` for another one, with its price | Google. **With a free key, Google may use the data and people may read it: public data only** |
| `nvidia` | `NVIDIA_API_KEY`. Uses Nemotron 3 Ultra for plans, analyses and texts, and Nemotron 3.5 Lightning for the rest. `nvidia/<model>` for another one, for example `nvidia/nvidia/nemotron-3.5-decision-8b` | NVIDIA. **Trial access: for tests, not production, and public data only** |
| `openai/<model>` | `OPENAI_API_KEY`, and the model's price in `LLM_PRICES` | OpenAI |
| `azure/<deployment>` | `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_ENDPOINT`, and the price | your Azure resource |
| `ollama/<model>` | Ollama running, with the model installed | nowhere: it runs on your computer |

- **Several providers.** Each task can have its own: `LLM_PLAN`, `LLM_EXTRACT`, `LLM_ANALYSE`, `LLM_WRITE`, `LLM_CHAT`, `LLM_CLASSIFY`. An empty one uses `LLM_DEFAULT`. For example `LLM_DEFAULT=gemini` with `LLM_EXTRACT=nvidia` and `LLM_CLASSIFY=nvidia`; both keys are then needed.
- **Spending.** `LLM_MONTHLY_BUDGET_USD` (20) limits each organisation per calendar month and `AGENT_MAX_COST_USD` (1) limits one agent run. The limit is checked before each call, so the last call can go slightly over it. Also set a limit in your provider's console.
- **Unknown prices.** A paid model without a price is refused, because its spending could not be limited.
- **Privacy.** Tokens, cost, duration and errors of each call are recorded. The objective and the proposed plan are stored with the project's organisation; prompts are not logged.
- **Choosing a model.** `python scripts/evaluate_planner.py <model>` scores a model on nine objectives in French, English and Arabic. It calls the real model and spends money, up to `--max-usd`.

## Keys for official APIs

Users can store keys themselves in **Collection → Keys for official APIs**: encrypted with `CREDENTIALS_KEY`, bound to one host. Keep a copy of `CREDENTIALS_KEY`: without it the stored keys cannot be read, and changing it means entering them again. Production refuses to start without it.

An operator can also provide a key from the settings. Users write source definitions, so a definition can never read server settings. To offer a key, set it with the one host allowed to receive it:

```
SOURCE_KEY_YOUTUBE=www.googleapis.com|your-key
```

A source then uses `${SOURCE_KEY_YOUTUBE}`, over HTTPS only.

## Firecrawl

`FIRECRAWL_API_KEY` sends public pages through Firecrawl; the addresses you collect are then known to that company. Hosts in `SSRF_ALLOW_HOSTS` stay on the local browser, which also takes over if Firecrawl fails. robots.txt and the crawl delay still apply, and its anti-bot proxies are never used. Each page costs one credit; `FIRECRAWL_MAX_PAGES` (10) limits one crawl.

## Scheduled runs

The `beat` service ticks once a minute and the workers start what is due. Two beats or several workers are harmless: each slot is claimed once in the database. Without Docker, the API ticks by itself.

## Web search for the Source Scout

`BRAVE_SEARCH_API_KEY` (paid) lets the Scout search the web. Search queries, which contain words from the objective, are then sent to Brave. Without a key the model proposes addresses from memory and a program checks each one.

## Messages

E-mail needs `SMTP_HOST` and the settings next to it. Slack and Teams use the address of an incoming webhook. Outgoing messages pass through the same guard as collection: private addresses and redirects are refused.

A **webhook** receives JSON, with these headers:

- `X-Sentinelle-Delivery`: identifier. The same one can arrive twice; ignore repeats.
- `X-Sentinelle-Timestamp` and `X-Sentinelle-Signature`: `v1=` followed by the HMAC-SHA256 of `<timestamp>.<body>` with the secret of the channel. Refuse old timestamps.

An agent left unfinished by a crash starts again within 25 minutes, after its last finished step, at most twice.

## Documents and search by meaning

Search by words always works. Set `EMBEDDING_MODEL` to add search by meaning. With a hosted provider, the text of every document is sent to it; with Ollama it stays on your machine. After changing the model, upload the documents again: vectors of different models cannot be compared.

With the AI on, the passages found for a question are sent to the model chosen for `chat`.

Expired documents are deleted every hour, file included. Backups keep them until the backup itself expires.

## Collect responsibly

Set `SCRAPER_USER_AGENT` with a real contact before collecting from real sites, and check each site's terms of use. Sentinelle obeys robots.txt and its crawl delay, but it cannot read terms of use for you.
