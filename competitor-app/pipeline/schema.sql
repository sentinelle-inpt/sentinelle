-- raw: what was scraped, and where its text is in MinIO. core: clean data. mart: answers for the business. ops: what the pipeline did.
CREATE SCHEMA IF NOT EXISTS raw; CREATE SCHEMA IF NOT EXISTS core; CREATE SCHEMA IF NOT EXISTS mart; CREATE SCHEMA IF NOT EXISTS ops;

CREATE TABLE IF NOT EXISTS ops.run (
  id bigserial PRIMARY KEY, started_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz, status text NOT NULL DEFAULT 'running',
  pages_stored int NOT NULL DEFAULT 0, pages_processed int NOT NULL DEFAULT 0, prices_loaded int NOT NULL DEFAULT 0, error text);

CREATE TABLE IF NOT EXISTS core.scan (
  id int PRIMARY KEY, business text NOT NULL, started_at timestamptz NOT NULL, finished_at timestamptz);
CREATE TABLE IF NOT EXISTS core.company (
  id int PRIMARY KEY, scan_id int NOT NULL REFERENCES core.scan(id), host text NOT NULL, name text NOT NULL, is_mine boolean NOT NULL, status text NOT NULL, UNIQUE (scan_id, host));

CREATE TABLE IF NOT EXISTS raw.page (
  id int PRIMARY KEY, company_id int NOT NULL REFERENCES core.company(id), url text NOT NULL, http_status int, error text, scraped_at timestamptz NOT NULL,
  object_key text UNIQUE, sha256 text, bytes int, processed_version int,
  CHECK (error IS NOT NULL OR (object_key IS NOT NULL AND sha256 IS NOT NULL)));

CREATE TABLE IF NOT EXISTS core.price (
  company_id int NOT NULL REFERENCES core.company(id), product_key text NOT NULL, page_id int NOT NULL REFERENCES raw.page(id), name text NOT NULL, kind text,
  price numeric(12,2) NOT NULL CHECK (price > 0), old_price numeric(12,2), currency text NOT NULL, quote text NOT NULL CHECK (quote <> ''), link text NOT NULL,
  PRIMARY KEY (company_id, product_key), CHECK (old_price IS NULL OR old_price > price));
CREATE INDEX IF NOT EXISTS price_product ON core.price (product_key);

CREATE TABLE IF NOT EXISTS core.fact (
  id int PRIMARY KEY, company_id int NOT NULL REFERENCES core.company(id), page_id int NOT NULL REFERENCES raw.page(id), aspect text NOT NULL, label text, value text NOT NULL,
  amount numeric, unit text, quote text NOT NULL CHECK (quote <> ''));

-- Typical price and spread of each company in each scan.
CREATE OR REPLACE VIEW mart.price_summary AS
SELECT c.scan_id, c.name AS company, c.is_mine, p.currency, count(*) AS products, min(p.price) AS cheapest,
  round(percentile_cont(0.25) WITHIN GROUP (ORDER BY p.price)::numeric, 2) AS quarter_below, round(percentile_cont(0.5) WITHIN GROUP (ORDER BY p.price)::numeric, 2) AS typical_price,
  round(percentile_cont(0.75) WITHIN GROUP (ORDER BY p.price)::numeric, 2) AS quarter_above, max(p.price) AS most_expensive
FROM core.price p JOIN core.company c ON c.id = p.company_id GROUP BY c.scan_id, c.id, p.currency;

CREATE OR REPLACE VIEW mart.sales AS
SELECT c.scan_id, c.name AS company, c.is_mine, count(*) AS products, count(p.old_price) AS on_sale, round(100.0 * count(p.old_price) / count(*), 1) AS percent_on_sale,
  round((percentile_cont(0.5) WITHIN GROUP (ORDER BY 100 * (1 - p.price / p.old_price)))::numeric, 1) AS usual_reduction
FROM core.price p JOIN core.company c ON c.id = p.company_id GROUP BY c.scan_id, c.id;

-- The same kind of product in my shop and at each competitor, when both list at least 3.
CREATE OR REPLACE VIEW mart.same_kind AS
WITH k AS (SELECT c.scan_id, c.id, c.name, c.is_mine, p.kind, p.currency, count(*) AS products, percentile_cont(0.5) WITHIN GROUP (ORDER BY p.price)::numeric AS typical
  FROM core.price p JOIN core.company c ON c.id = p.company_id WHERE p.kind IS NOT NULL GROUP BY c.scan_id, c.id, p.kind, p.currency HAVING count(*) >= 3)
SELECT m.scan_id, m.kind, round(m.typical, 2) AS my_price, m.products AS my_products, o.name AS competitor, round(o.typical, 2) AS their_price, o.products AS their_products, round(100 * (m.typical / o.typical - 1), 1) AS percent_difference
FROM k m JOIN k o ON o.scan_id = m.scan_id AND o.kind = m.kind AND o.currency = m.currency AND NOT o.is_mine WHERE m.is_mine;

-- Products whose price is not the one of the scan before.
CREATE OR REPLACE VIEW mart.price_changes AS
SELECT * FROM (SELECT c.scan_id, c.name AS company, p.name AS product, p.currency, lag(p.price) OVER w AS price_before, p.price AS price_now
  FROM core.price p JOIN core.company c ON c.id = p.company_id WINDOW w AS (PARTITION BY c.host, p.product_key, p.currency ORDER BY c.scan_id)) x WHERE price_before IS DISTINCT FROM price_now AND price_before IS NOT NULL;

-- How far the data can be trusted.
CREATE OR REPLACE VIEW mart.data_quality AS
SELECT c.scan_id, c.name AS company, count(r.id) AS pages_asked, count(r.object_key) AS pages_stored, count(r.id) - count(r.object_key) AS pages_failed, sum(r.bytes) AS bytes_stored,
  (SELECT count(*) FROM core.price p WHERE p.company_id = c.id) AS products, (SELECT count(*) FROM core.fact f WHERE f.company_id = c.id) AS proven_facts
FROM core.company c LEFT JOIN raw.page r ON r.company_id = c.id GROUP BY c.id;
