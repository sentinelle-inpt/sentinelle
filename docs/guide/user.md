# User guide

## Find your way

- **Home** shows the latest findings and your recent projects.
- **Ctrl+K** opens a search to jump to any page or project.
- The icons at the top change language (French, English, Arabic) and theme (light, dark, or like your computer).

## Create a project

Select **New project**, then choose one of three ways.

| Way | Use it when |
|---|---|
| **Propose a plan** | You can describe the goal in a sentence and an administrator has switched the AI on |
| **Use this template** | Your market looks like one of the examples, or you want to try the demo |
| **Set everything by hand** | You know exactly which pages to read |

### Review a proposed plan

The AI proposes the scope, competitors, attributes to compare, sources, news searches, keywords, key figures, analyses, charts and collection frequency. Each line has a reason and a confidence level. Keep, **edit** or **remove** every line, and **add** what is missing. Nothing is collected and no project exists until you select **Create the project**; your choices then become configuration version 1.

- Competitors and addresses in a plan are **not checked yet**. The AI can be wrong: confirm that each one exists.
- A website shows today's prices only, so price history starts at your first run.
- The frequency is saved but off. Switch it on in the **Collection** tab.

### Before the first run

Each web page needs extraction rules: where each item sits on the page, and where its fields are. In **Configuration & sources**, pages marked *rules missing* need them; select **Extraction rules**. RSS feeds need none. With the AI on, **Collection → Write the rules with AI** prepares them; you see a sample before you approve.

**Several pages of one site** (needs Firecrawl): in **Extraction rules**, add `"crawl": {"limit": 5, "include_paths": ["catalogue/page-.*"]}` next to `baseSelector`. Every record keeps the address of its own page. You can also enter only `{"crawl": {"limit": 5}}` and let the AI write the rest.

Changing a project's settings creates a new version. Earlier runs keep the version they used.

## Collection tab

- **Automatic runs.** Every hour, day, week or month, in the project's time zone. If the system was off, missed runs are done once, not once each. A run that cannot start says why.
- **Find sources.** The Scout proposes pages and feeds, opens each one and shows whether robots.txt allows it. Nothing is collected until you select **Approve**.
- **Import a file.** CSV or Excel, column names in the first row. The column that names the item is required. `competitor` and `country` are optional; `observed_on` (2026-09-30) gives past prices their real date. The file is read once, at the next run.
- **Source health.** Reliability over the last ten runs, recent ones counting more.
- **Page changed.** The page no longer fits its rules. With the AI on, new rules are prepared and wait for your approval; the old ones stay until then.
- **Keys for official APIs.** Encrypted, shared by your organisation and sent only to the host you name. They are never shown again.

## Dashboards tab

- **Create a dashboard** makes a first one from the project's settings, without AI.
- **Edit** lets you drag cards, change what they show, add or remove them. Each save is a new version; if someone else saved meanwhile, you are told.
- **Data and sources**, under every chart, shows the exact query, the figures and the records behind them.
- **Ask** turns a question into a chart. The AI writes the query and never sees your figures. **Design with AI** builds a whole dashboard.
- An average over time also moves when products join or leave it. The chart says so when that happens: split by item to see real price changes.

## More analyses

Choose them at the bottom of **Analysis**; they apply from the next run. A forecast needs 8 days of prices over two weeks, and always shows its method and range.

## Alerts tab

- A **rule** is checked after each run, against the run before: price change, limit crossed, new item, out of stock, news spike, negative news.
- One run gives at most one alert per rule, whatever the number of items.
- **Where messages go:** e-mail, Slack, Teams or a webhook. During quiet hours, messages wait until the end of the period.
- A message that fails is tried again after 1, 5, 30 and 120 minutes, then given up. The reason is shown.

## Agents tab

- **Explain the last run** writes short insights; **Prepare a summary to send** writes one and waits for your approval. Once approved, it goes to every channel of your organisation.
- **Same item or not?** lists names that look alike. The AI can give an opinion; only you can join them, and joining cannot be undone from the screen.
- Below, each agent's steps, cost, and the reason if it was stopped.

## Documents tab

- **Upload** PDF, Word, PowerPoint, Excel, CSV, text or HTML files. They are visible to people who can open the project, never to other organisations.
- **Ask your documents.** Each statement carries a number that leads to the passage and page it comes from. If the documents do not answer, the page says so.
- Statements without a source, or with a figure the source does not contain, are left out and counted.
- **With the AI off** you still get the closest passages.
- Conversations are private to you.
- **Personal data.** E-mails, phone numbers, IBANs, payment cards and Moroccan identity numbers are counted. Tick the box to hide them in search and answers. Detection is by written form: names and addresses are not found.
- A scanned PDF has no text: run OCR on it first.

## Read a run

| Status | Meaning |
|---|---|
| Completed | Every source was collected |
| Partially completed | At least one source failed, was refused, or had missing values. The rest is usable |
| Failed | Nothing could be collected, or a step stopped |

A source is **skipped** when the site's robots.txt forbids it, when robots.txt cannot be read, or when the address is private.

Prices in different currencies are converted with a dated exchange rate, shown with its source. Without a recent rate they are listed but not compared.

## Current limits

- Summaries and findings are written in English, whatever the interface language.
- The Arabic interface has not been reviewed by a native speaker.
- News searches from a plan are saved but not collected by themselves: add them as RSS sources.
