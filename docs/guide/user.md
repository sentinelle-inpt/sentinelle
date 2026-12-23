# User guide

## Find your way

- **Home** shows the latest findings and your recent projects.
- **Ctrl+K** opens a search to jump to any page or project.
- The icons at the top change language (French, English, Arabic) and theme (light, dark, or like your computer).

## Create a project

1. Select **New project** and give it a name.
2. Write the objective and choose the analyses.
3. Add topics, keywords and the currency of prices.
4. Add sources. A web page needs an extraction schema: where each product sits on the page, and where its fields are.
5. Save as a draft, or save and launch.

Changing a project's settings creates a new version. Earlier runs keep the version they used.

## Read a run

| Status | Meaning |
|---|---|
| Completed | Every source was collected |
| Partially completed | At least one source failed, was refused, or had missing values. The rest is usable |
| Failed | Nothing could be collected, or a step stopped |

A source is **skipped** when the site's robots.txt forbids it, when robots.txt cannot be read, or when the address is private.

Products priced in different currencies are listed but not compared. Conversion arrives in Phase 1.

## Current limits

- Summaries and findings are written in English, whatever the interface language.
- The Arabic interface has not been reviewed by a native speaker.
- Country, language and keywords are saved with the project but do not filter results yet (Phase 1).
