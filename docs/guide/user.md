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

- Competitors and addresses are **not checked yet**. The AI can be wrong: confirm that each one exists.
- A website shows today's prices only, so price history starts at your first run.
- The frequency is saved, but runs do not start by themselves yet.

### Before the first run

Each web page needs extraction rules: where each item sits on the page, and where its fields are. In **Configuration & sources**, pages marked *rules missing* need them; select **Extraction rules**. RSS feeds need none.

Changing a project's settings creates a new version. Earlier runs keep the version they used.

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
- News searches, key figures, charts and frequency from a plan are saved but not used yet. They arrive with Phases 3 and 5.
