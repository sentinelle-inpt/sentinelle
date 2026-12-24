# Competitor comparison app

Compares a business with its competitors from their public websites. Every value links to the sentence that proves it.

- **App:** Next.js, with Firecrawl to read pages and Gemini to find answers. Code checks each quote and number.
- **Data:** SQLite for the app, MinIO for raw pages, PostgreSQL for clean data and SQL analysis.

## Run it with Docker
1. Create `.env.local` in this folder with your own `GEMINI_API_KEY=` and `FIRECRAWL_API_KEY=`.
2. Copy `docker/env.example` to `docker/.env` and choose 2 passwords.
3. In the `docker` folder: `docker compose up -d --build`, then open http://127.0.0.1:3100 and create an account.

Keys, passwords and scraped data are not in this repository. More details: [docker/PRESENTATION.md](docker/PRESENTATION.md).
