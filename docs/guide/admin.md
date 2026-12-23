# Administration

## Settings

Copy `.env.example` to `.env`. Each variable is explained there. With `APP_ENV=production` the application refuses to start if the login secret is an example value, the database is SQLite, tasks run inside the API, or a private host is allowed.

!!! warning
    Phase 0 is not ready for the open internet: there is no HTTPS proxy, login throttling or backup yet. They are planned for Phases 7 and 8.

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

## Keys for official APIs

Users write source definitions, so a definition can never read server settings. To offer a key, set it with the one host allowed to receive it:

```
SOURCE_KEY_YOUTUBE=www.googleapis.com|your-key
```

A source then uses `${SOURCE_KEY_YOUTUBE}`, over HTTPS only.

## Collect responsibly

Set `SCRAPER_USER_AGENT` with a real contact before collecting from real sites, and check each site's terms of use. Sentinelle obeys robots.txt and its crawl delay, but it cannot read terms of use for you.
