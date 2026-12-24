"""Acquisition multi-agent workflow (owner: M3), orchestrated with LangGraph.

    START -> Planner -> Safety Guard -> Collector -> Validator -> Handoff -> END
                                          ^              |
                                          +--- retry ----+   (failed page -> other browser connector)

Input : list[SourceSpec] + execution context        (sentinelle_contracts)
Output: AcquisitionOutput(tasks, records, log)       (sentinelle_contracts)
No database access here: the backend persists the output (keeps this module testable offline).
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph

from sentinelle_contracts import (AcquisitionOutput, ExtractedRecord, RecordType, SourceSpec,
                                  SourceType, TaskOutcome, TaskStatus, UnsafeURLError, validate_url)

from ..common.storage import Storage
from . import llm
from .connectors.api_connector import ApiConnector
from .connectors.base import BaseConnector
from .connectors.crawl4ai_connector import Crawl4AIConnector
from .connectors.firecrawl_connector import FirecrawlConnector, firecrawl_enabled, split_schema
from .connectors.file_connector import FileConnector
from .connectors.playwright_connector import PlaywrightConnector
from .connectors.rss_connector import RssConnector
from .egress import EgressGuard
from .safety import DomainRateLimiter, RobotsCache

MAX_ATTEMPTS = 2
CONCURRENCY = 3
CONNECTOR_FOR = {SourceType.STATIC_PAGE: "crawl4ai", SourceType.DYNAMIC_PAGE: "crawl4ai",
                 SourceType.API: "api", SourceType.RSS_FEED: "rss", SourceType.FILE: "file"}
FALLBACK = {"firecrawl": "crawl4ai", "crawl4ai": "playwright", "playwright": "crawl4ai", "api": "api", "rss": "rss", "file": "file"}
RECORD_TYPE = {"rss": RecordType.NEWS_ARTICLE, "api": RecordType.API_ITEM}
SNAPSHOT_EXT = {"api": ("json", "application/json"), "rss": ("xml", "application/xml"), "file": ("csv", "text/csv")}


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Job(TypedDict):
    spec: SourceSpec
    outcome: TaskOutcome
    attempts: int


class State(TypedDict, total=False):
    ctx: dict[str, Any]
    jobs: list[Job]
    records: list[ExtractedRecord]
    log: list[str]


def _observed(item: dict[str, Any], default: datetime) -> datetime:
    """An imported row may say when its value was true."""
    try:
        d = datetime.fromisoformat(str(item["observed_on"]))
    except (KeyError, ValueError):
        return default
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def build_graph(storage: Storage, egress: EgressGuard, project_id: UUID | None = None,
                credentials: dict[str, tuple[str, str]] | None = None):
    connectors: dict[str, BaseConnector] = {
                  "crawl4ai": Crawl4AIConnector(egress.url), "playwright": PlaywrightConnector(egress.url),
                  "api": ApiConnector(egress.url, credentials), "rss": RssConnector(egress.url),
                  "file": FileConnector(storage, f"imports/{project_id}/")}
    robots, limiter = RobotsCache(egress.url), DomainRateLimiter()
    connectors["firecrawl"] = FirecrawlConnector(egress.url, robots.crawl_delay)

    def log(state: State, agent: str, msg: str) -> None:
        state["log"].append(f"[{agent}] {msg}")

    async def planner(state: State) -> State:
        jobs: list[Job] = []
        for spec in state["ctx"]["sources"]:
            connector = CONNECTOR_FOR[spec.source_type]
            if spec.source_type == SourceType.DYNAMIC_PAGE and not spec.wait_for:
                spec = spec.model_copy(update={"wait_for": "css:body"})
            outcome = TaskOutcome(source_id=spec.source_id, source_name=spec.name,
                                  status=TaskStatus.PENDING, connector=connector)
            if spec.extraction_schema is None and connector == "crawl4ai" and llm.llm_config():
                try:
                    validate_url(spec.url)
                    if why := await robots.check(spec.url):
                        raise PermissionError(why)
                    probe = await connectors["crawl4ai"].fetch(spec.url, wait_for=spec.wait_for, screenshot=False)
                    schema = await asyncio.to_thread(llm.generate_css_schema, probe.html,
                                                     f"{state['ctx']['objective']}. Extract every item card.")
                    spec = spec.model_copy(update={"extraction_schema": schema})
                    outcome.notes.append("extraction schema written by the LLM")
                except Exception as e:  # never stop the run for an optional feature
                    outcome.notes.append(f"LLM schema generation failed: {e}")
            if connector == "crawl4ai" and firecrawl_enabled(spec.url):
                connector = outcome.connector = "firecrawl"
            log(state, "planner", f"{spec.name}: {spec.source_type.value} -> {connector}")
            jobs.append(Job(spec=spec, outcome=outcome, attempts=0))
        return {"jobs": jobs, "log": state["log"]}

    async def guard(state: State) -> State:
        for job in state["jobs"]:
            spec, out = job["spec"], job["outcome"]
            if spec.source_type == SourceType.FILE:            # no network: the connector checks who owns the file
                continue
            try:
                validate_url(spec.url)
            except UnsafeURLError as e:
                out.status, out.error = TaskStatus.SKIPPED, f"blocked by SSRF policy: {e}"
                log(state, "guard", f"BLOCKED {spec.url}: {e}")
                continue
            # An official API is governed by its terms of use, not by robots.txt, but only if declared so.
            official = spec.source_type == SourceType.API and (spec.extraction_schema or {}).get("official_api") is True
            if not official and (reason := await robots.check(spec.url)):
                out.status, out.error = TaskStatus.SKIPPED, reason
                log(state, "guard", f"SKIPPED {spec.url}: {reason}")
                continue
            log(state, "guard", f"allowed {spec.url}")
        return {"jobs": state["jobs"], "log": state["log"]}

    async def allowed_page(job: Job, url: str) -> bool:
        """Pages discovered by a crawl go through the same checks as the registered URL."""
        try:
            validate_url(url)
            why = await robots.check(url)
        except UnsafeURLError as e:
            why = str(e)
        if why:
            job["outcome"].notes.append(f"crawled page dropped: {url} ({why})")
        return not why

    async def collector(state: State) -> State:
        ctx, records = state["ctx"], state["records"]
        sem = asyncio.Semaphore(CONCURRENCY)

        async def run(job: Job) -> None:
            spec, out = job["spec"], job["outcome"]
            async with sem:
                schema = spec.extraction_schema
                if out.connector in ("crawl4ai", "playwright"):
                    schema, crawl = split_schema(schema)
                    if crawl is not None:
                        out.notes.append("crawling needs Firecrawl: only the first page was read")
                await limiter.wait(spec.url, robots.crawl_delay(spec.url))
                out.status, out.started_at = TaskStatus.RUNNING, _now()
                job["attempts"] += 1
                res = await connectors[out.connector].fetch(
                    spec.url, extraction_schema=schema, wait_for=spec.wait_for)
                out.finished_at = _now()
                if res.ok and (res.status_code or 200) >= 400:      # an error page is not data
                    res.ok, res.error = False, f"HTTP {res.status_code}"
                if not res.ok:
                    out.status, out.error = TaskStatus.FAILED, (res.error or "fetch failed")[:500]
                    log(state, "collector", f"{spec.name}: FAILED via {out.connector}")
                    return
                if res.final_url and res.final_url != spec.url and (why := await robots.check(res.final_url)):
                    out.status, out.error = TaskStatus.SKIPPED, f"redirected to {res.final_url}: {why}"
                    log(state, "collector", f"{spec.name}: result discarded, {out.error}")
                    return
                base = f"raw/{ctx['execution_id']}/{spec.source_id}"
                ext, ctype = SNAPSHOT_EXT.get(out.connector, ("html", "text/html"))
                pages = [p for p in res.pages if await allowed_page(job, p.url)] if res.pages else [res]
                count = 0
                for i, page in enumerate(pages):               # each record points to its own page (evidence)
                    n = f"-{i + 1}" if i else ""
                    raw_key = storage.put(f"{base}/snapshot{n}.{ext}", page.html.encode("utf-8"), ctype)
                    shot_key = storage.put(f"{base}/screenshot{n}.png", page.screenshot_png, "image/png") \
                        if page.screenshot_png else None
                    items = page.items if out.connector == "file" else page.items[: ctx["max_items"] - count]
                    count += len(items)
                    for item in items:
                        records.append(ExtractedRecord(
                            execution_id=ctx["execution_id"], project_id=ctx["project_id"],
                            config_version=ctx["config_version"], source_id=spec.source_id,
                            source_url=page.url if res.pages else spec.url,
                            competitor=(out.connector == "file" and item.get("competitor")) or spec.competitor,
                            **({"collected_at": _observed(item, _now())} if out.connector == "file" else {}),
                            record_type=RECORD_TYPE.get(out.connector, RecordType.PRODUCT_OFFER),
                            fields=item, raw_storage_key=raw_key, screenshot_key=shot_key))
                if res.pages:
                    out.notes.append(f"{len(pages)} pages crawled")
                out.status, out.error, out.records = TaskStatus.SUCCEEDED, None, count
                log(state, "collector", f"{spec.name}: HTTP {res.status_code}, {count} items via {out.connector}")

        await asyncio.gather(*(run(j) for j in state["jobs"] if j["outcome"].status == TaskStatus.PENDING))
        return {"jobs": state["jobs"], "records": records, "log": state["log"]}

    async def validator(state: State) -> State:
        for job in state["jobs"]:
            spec, out = job["spec"], job["outcome"]
            if out.status == TaskStatus.FAILED and job["attempts"] < MAX_ATTEMPTS \
                    and FALLBACK[out.connector] != out.connector:
                out.connector, out.status = FALLBACK[out.connector], TaskStatus.PENDING
                out.notes.append(f"retried with connector '{out.connector}' ({(out.error or 'failed')[:150]})")
                log(state, "validator", f"{spec.name}: retry with {out.connector}")
                continue
            if out.status != TaskStatus.SUCCEEDED:
                continue
            rows = [r for r in state["records"] if r.source_id == spec.source_id]
            if not rows:
                out.status = TaskStatus.PARTIAL
                out.notes.append("page fetched but 0 items extracted: check the extraction schema")
            else:
                missing = sum(1 for r in rows for v in r.fields.values() if v in (None, ""))
                if missing:
                    out.status = TaskStatus.PARTIAL
                    out.notes.append(f"{missing} of {sum(len(r.fields) for r in rows)} values missing on the page")
            log(state, "validator", f"{spec.name}: {out.status.value} ({len(rows)} records)")
        return {"jobs": state["jobs"], "log": state["log"]}

    def route(state: State) -> str:
        return "collector" if any(j["outcome"].status == TaskStatus.PENDING for j in state["jobs"]) else "handoff"

    async def handoff(state: State) -> State:
        seen, unique = set(), []
        for r in state["records"]:
            if (r.source_id, r.content_hash) not in seen:
                seen.add((r.source_id, r.content_hash))
                unique.append(r)
        for c in connectors.values():
            await c.close()
        for b in dict.fromkeys(egress.blocked):
            log(state, "guard", f"BLOCKED connection to {b}")
        log(state, "handoff", f"{len(unique)} records handed to processing")
        return {"records": unique, "log": state["log"]}

    g = StateGraph(State)
    for name, fn in [("planner", planner), ("guard", guard), ("collector", collector),
                     ("validator", validator), ("handoff", handoff)]:
        g.add_node(name, fn)
    g.add_edge(START, "planner")
    g.add_edge("planner", "guard")
    g.add_edge("guard", "collector")
    g.add_edge("collector", "validator")
    g.add_conditional_edges("validator", route, {"collector": "collector", "handoff": "handoff"})
    g.add_edge("handoff", END)
    return g.compile()


async def run_acquisition_async(sources: list[SourceSpec], *, execution_id: UUID, project_id: UUID,
                                config_version: int, storage: Storage, objective: str = "",
                                max_items: int = 200,
                                credentials: dict[str, tuple[str, str]] | None = None) -> AcquisitionOutput:
    async with EgressGuard() as egress:
        final = await build_graph(storage, egress, project_id, credentials).ainvoke({
            "ctx": {"sources": sources, "execution_id": execution_id, "project_id": project_id,
                    "config_version": config_version, "objective": objective, "max_items": max_items},
            "jobs": [], "records": [], "log": [],
        })
    return AcquisitionOutput(tasks=[j["outcome"] for j in final["jobs"]],
                             records=final["records"], log=final["log"])


def run_acquisition(sources: list[SourceSpec], **kwargs) -> AcquisitionOutput:
    """Synchronous entry point used by the Celery worker."""
    return asyncio.run(run_acquisition_async(sources, **kwargs))


def fetch_page(url: str, wait_for: str | None = None) -> str:
    """One page, under the same rules as a collection. Raises ValueError with the reason if it may not or cannot be read."""
    async def run() -> str:
        async with EgressGuard() as egress:
            try:
                validate_url(url)
            except UnsafeURLError as e:
                raise ValueError(str(e)) from e
            robots, browser = RobotsCache(egress.url), Crawl4AIConnector(egress.url)
            if why := await robots.check(url):
                raise ValueError(why)
            try:
                res = await browser.fetch(url, wait_for=wait_for, screenshot=False)
            finally:
                await browser.close()
            if not res.ok or (res.status_code or 200) >= 400:
                raise ValueError(res.error or f"HTTP {res.status_code}")
            if res.final_url and res.final_url != url and (why := await robots.check(res.final_url)):
                raise ValueError(f"redirected to a page that is {why}")
            return res.html
    return asyncio.run(run())
