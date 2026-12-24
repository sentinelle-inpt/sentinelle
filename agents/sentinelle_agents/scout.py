"""Source Scout: objective and competitors -> addresses to approve. It proposes; it never collects."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel

from sentinelle_llm import LLMRequest, load_prompt, untrusted

from .framework import AgentError, AgentSpec, Budget, State, Toolbox
from .planner import LANGUAGES

MAX_CANDIDATES = 40


class Candidate(BaseModel):
    name: str
    url: str
    type: Literal["static_page", "dynamic_page", "rss_feed"]
    competitor: Optional[str]
    country_iso2: Optional[str]
    reason: str
    confidence: Literal["high", "medium", "low"]


class ScoutDraft(BaseModel):
    search_queries: list[str]
    candidates: list[Candidate]


class ScoutChoice(BaseModel):
    candidates: list[Candidate]


def _facts(state: State) -> str:
    return untrusted(f"Objective: {state['objective']}\nCompetitors: {', '.join(state.get('competitors', [])) or 'none named'}\n"
                     f"Countries: {', '.join(state.get('countries', [])) or 'any'}\nKeywords: {', '.join(state.get('keywords', []))}\n"
                     f"Already followed: {', '.join(state.get('known_urls', [])) or 'nothing'}")


def propose(state: State, box: Toolbox) -> State:
    prompt = load_prompt("scout")
    system = prompt.render(language=LANGUAGES.get(state.get("language", "en"), "English"))
    draft = box.llm.structured("extract", LLMRequest(system, _facts(state), prompt_version=prompt.id), ScoutDraft)
    return {"candidates": [c.model_dump() for c in draft.candidates], "queries": draft.search_queries[:6]}


def search(state: State, box: Toolbox) -> State:
    """Real search results, when a search provider is configured. Otherwise the model's own candidates remain."""
    hits: list[dict[str, Any]] = []
    for q in state["queries"]:
        hits += box.use("web_search", query=q, country=(state.get("countries") or [None])[0])
    if not hits:
        return {"queries": None}
    prompt = load_prompt("scout_results")
    shown = "\n".join(f"- {h['title']} | {h['url']} | {h['description']}" for h in hits[:60])
    system = prompt.render(language=LANGUAGES.get(state.get("language", "en"), "English"))
    picked = box.llm.structured("extract", LLMRequest(system, _facts(state) + "\n" + untrusted(shown), prompt_version=prompt.id), ScoutChoice)
    real = {h["url"] for h in hits}                                   # an address the search did not return is not kept
    return {"queries": None, "candidates": [c.model_dump() for c in picked.candidates if c.url in real] + state["candidates"]}


def verify(state: State, box: Toolbox) -> State:
    known = set(state.get("known_urls", []))
    unique: dict[str, dict[str, Any]] = {}
    for c in state["candidates"]:
        if c["url"] not in known:
            unique.setdefault(c["url"], c)
    found = list(unique.values())[:MAX_CANDIDATES]
    if not found:
        raise AgentError("The Scout found no new address. Name competitors or widen the objective.")
    probes = {p["url"]: p for p in box.use("probe", urls=[c["url"] for c in found])}
    out = [{**c, "probe": probes[c["url"]]} for c in found]
    for c in list(out):                                               # a site that announces a feed: propose the feed too
        for f in c["probe"]["feeds"][:1]:
            if f not in unique and f not in known:
                unique[f] = c
                out.append({**c, "name": f"{c['name']} (feed)"[:160], "url": f, "type": "rss_feed", "probe": None})
    pending = [c for c in out if c["probe"] is None]
    if pending:
        probes = {p["url"]: p for p in box.use("probe", urls=[c["url"] for c in pending])}
        for c in pending:
            c["probe"] = probes[c["url"]]
    for c in out:
        if c["probe"]["kind"] == "feed":
            c["type"] = "rss_feed"
    return {"candidates": None, "proposals": out}


SCOUT = AgentSpec(
    name="scout", purpose="Finds public pages and feeds that could serve the objective, and checks each one.",
    steps=(("propose", propose), ("search", search), ("verify", verify)), tools=("web_search", "probe"),
    permissions=("reads the project's objective and competitors", "opens public pages that robots.txt allows",
                 "cannot collect data: every address waits for your approval"), budget=Budget(seconds=600, tokens=150_000))
