# Competitor comparison: running and presenting the project

## 1. Start it

You need Docker Desktop, running. Then, in a terminal:

```
cd docker
docker compose up -d --build
docker compose ps
```

| What | Address | Login |
|---|---|---|
| Web app | http://127.0.0.1:3100 | your account in the app |
| MinIO (raw pages) | http://127.0.0.1:9101 | `MINIO_USER` and `MINIO_PASSWORD` in `docker/.env` |
| Adminer (Postgres) | http://127.0.0.1:8181 | System: PostgreSQL, server `postgres`, then `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB` in `docker/.env` |

- Stop: `docker compose down`. The data stays in the volumes.
- See the pipeline work: `docker compose logs -f pipeline`

The containers start with a snapshot of the data. After that, they and `npm run dev` have **separate data**.
To start again from newer data: `docker compose down`, `node docker/snapshot.mjs` (from the project folder),
`docker volume rm competitor-app_app-data competitor-app_postgres-data competitor-app_minio-data`, then `docker compose up -d`.
The third command deletes the containers' data, including scans made in the Docker app.

## 2. The architecture on one slide

```
 Competitor websites
        |  Firecrawl API: list the pages, read them as clean text
        v
 +--------------+   page text    +------------+
 |  Web app     | <------------> | Gemini API |  finds the answers, with a quote
 |  (Next.js)   |                +------------+
 |  SQLite      |  working data; code checks every quote and number
 +--------------+
        |  pipeline, every 60 seconds
        v
 +--------------+   read back,   +----------------------------+
 |  MinIO       | -------------> |  PostgreSQL                |
 |  raw pages   |   check, clean |  raw > core > mart  + ops  |
 +--------------+                +----------------------------+
                                        |  SQL views
                                        v
                                  prices, sales, gaps, quality
```

**In one sentence:** "We collect public web pages, keep the originals, turn them into clean and proven data, and answer business questions with it."

## 3. Data storage: what to say

| Store | Holds | Why this one |
|---|---|---|
| **SQLite** | The app's working data: accounts, settings, scans | 1 user on 1 computer. No server needed |
| **MinIO** | Each page as it was scraped, 1 file per page | Made for many files of any shape. Same interface as Amazon S3 |
| **PostgreSQL** | Companies, prices, facts | Relations, rules on the data, and statistics in SQL |

Good practices you can show:
1. **Raw data is never changed.** If the cleaning code improves, everything is recalculated from MinIO without scraping again.
2. **Files are organised by scan and site:** `scan=4/site=mievic.ma/page-120.md`.
3. **Each file has a SHA-256 fingerprint.** The pipeline stops if a file no longer matches it.
4. **Layers in Postgres:** `raw` (index of files), `core` (clean tables), `mart` (business answers), `ops` (log of runs).
5. **The database refuses bad data:** a price must be above 0, an old price must be higher than the new one, and a quote is required.
6. **Privacy:** accounts and passwords are never copied to MinIO or Postgres. Only public pages are read.

## 4. Data processing: what to say

The pipeline (`pipeline/run.ts`) is an **ELT**: extract, load the raw data, then transform.

1. **Extract:** read the new pages from the app.
2. **Load:** store the text in MinIO, and its address and fingerprint in Postgres.
3. **Transform:** read it back, find products and prices, sort them into kinds.
4. **Check:** each price must come with the words of the page that prove it.
5. **Publish:** SQL views calculate typical prices, sales, differences and changes.

Words the professor may expect:
- **Idempotent:** running it twice gives the same result, with no duplicates.
- **Incremental:** only new pages are processed.
- **Transaction:** a page and its prices are saved together, or not at all.
- **Lineage:** any number can be followed back to a table row, a file in MinIO, and a web page.
- **Micro-batch:** it runs every minute. It is not streaming.

## 5. Firecrawl: what to say

Firecrawl is a **scraping service**, not an AI agent that decides by itself. The "agent" behaviour comes from the app, which directs 3 parts:

| Step | Who | What |
|---|---|---|
| Find | Firecrawl `search` | Finds possible competitors, if you do not name them |
| List | Firecrawl `map`, and the links of the homepage | Finds the pages of each site |
| **Decide** | Gemini | Chooses the pages most likely to answer your questions |
| Read | Firecrawl `scrape` | Opens the page like a browser and returns clean text (Markdown) |
| **Extract** | Gemini | Gives each answer with an exact quote |
| **Verify** | Our code | Rejects an answer if the quote or the number is not on the page |

Good practices you can show:
- **Limits:** a maximum number of pages per site, so the cost is known before the scan.
- **Rate limit:** the free plan allows about 10 pages a minute. The app waits and tries again.
- **Errors stay visible:** a failed page is saved with its reason. "Not found" is never shown as "no".
- **Security:** private and local addresses are refused, and instructions hidden in a web page are ignored.
- **Same country for all pages**, because sites change prices with the visitor.
- **Ethics:** public pages only, no personal data, few requests. For a commercial use, check each site's terms and `robots.txt`.

## 6. Demo in 7 minutes

1. **The problem (1 min):** comparing competitors by hand is slow and has no proof.
2. **The app (2 min):** open Price Analysis, then click a price to show its quote and link. This is your strongest moment.
3. **MinIO (1 min):** open `raw-pages`, then 1 scan and 1 site. "This is the original."
4. **Postgres (2 min):** run the queries below in Adminer.
5. **Quality and limits (1 min):** show `mart.data_quality` and say what the project cannot do.

```sql
-- Typical price of each shop, latest scan
SELECT company, products, cheapest, typical_price, most_expensive
FROM mart.price_summary WHERE scan_id = (SELECT max(scan_id) FROM mart.price_summary) ORDER BY typical_price;

-- Same kind of product: us and them
SELECT kind, my_price, competitor, their_price, percent_difference
FROM mart.same_kind WHERE scan_id = (SELECT max(scan_id) FROM mart.same_kind) ORDER BY percent_difference DESC;

-- From a price back to its original file (lineage)
SELECT p.name, p.price, p.quote, r.object_key, r.url, r.scraped_at
FROM core.price p JOIN raw.page r ON r.id = p.page_id ORDER BY p.price DESC LIMIT 5;

-- Can we trust the data?
SELECT * FROM mart.data_quality ORDER BY scan_id DESC;

-- What the pipeline did
SELECT * FROM ops.run ORDER BY id DESC LIMIT 5;
```

**Do not start a live scan in front of the professor.** It takes minutes and depends on daily API limits. Show saved data, and have screenshots ready in case the network or Docker fails.

## 7. Questions to prepare

- **Why 3 stores for so little data?** "One would be enough at this size. I separated them to show the roles: working data, raw data, analysis."
- **Does the app read from Postgres?** "No. The app works on SQLite, and Postgres is the analysis database fed by the pipeline. That separation is common: analysis does not slow the app."
- **How do you avoid AI inventing facts?** "Gemini must give a quote, and code checks it in the saved page. Statistics are calculated by code and SQL only."
- **Why not Spark or Kafka?** "There are a few hundred pages. They would add work without a benefit. If the volume grew, MinIO files could be read by Spark as they are."
- **What are the limits?** "We see the pages read, not whole catalogues. Kinds of products come from their names. Revenue and margins are not public."
- **What would you do next?** "Run it on a schedule with a tool such as Airflow, add alerts on price changes, and make backups."

## 8. Before you share the project

- Never share `.env.local` or `docker/.env`: they hold your keys and passwords. The image does not contain them.
- `docker/seed/app.db` holds your account's email and hashed password. Share it only with someone you trust.
- To give the image as a file: `docker save competitor-app:1.0 -o competitor-app.tar`. The other person also needs the `docker` folder, with their own `.env` made from `env.example`.
