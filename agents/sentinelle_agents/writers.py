"""Analyst, Report Writer and Matcher. The writers only see findings, and code removes what no finding supports."""
from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel

from sentinelle_llm import LLMRequest, Passage, load_prompt, untrusted
from sentinelle_llm.grounding import ground

from .framework import AgentError, AgentSpec, Budget, NeedsApproval, State, Toolbox

LANGUAGES = {"fr": "French", "en": "English", "ar": "Arabic"}
SHAPES = {"analyst": "three to six short insights, one paragraph each", "report_writer": "an executive summary of at most 250 words, in short paragraphs"}


def gather(state: State, box: Toolbox) -> State:
    findings = box.use("findings")
    if not findings:
        raise AgentError("There is no finding to write about yet. Run the project first.")
    return {"findings": findings}


def write(state: State, box: Toolbox) -> State:
    prompt = load_prompt("insights")
    passages = [Passage(f["id"], f"{f['title']}. {f['detail']} (confidence: {f['confidence']})", f["analysis"]) for f in state["findings"]]
    system = prompt.render(shape=SHAPES[box.spec.name], language=LANGUAGES.get(state.get("language", "en"), "English"))
    segments = box.llm.cited("write", LLMRequest(system, "Write it now.", max_tokens=4_000, prompt_version=prompt.id), passages)
    out = ground(segments, passages)
    if not out.found:
        raise AgentError("Nothing could be written that the findings support.")
    used = {c for s in out.segments for c in s.cites}
    return {"segments": [{"text": s.text, "cites": list(s.cites)} for s in out.segments], "dropped": out.dropped,
            "sources": [f for f in state["findings"] if f["id"] in used], "findings": None}


def approve(state: State, box: Toolbox) -> State:
    if box.decision is None:
        raise NeedsApproval("Send this summary?", {k: state[k] for k in ("segments", "dropped", "sources")})
    return {"approved": bool(box.decision.get("approved"))}


ANALYST = AgentSpec(
    name="analyst", purpose="Explains the findings of the last run, with their sources.", steps=(("gather", gather), ("write", write)),
    tools=("findings",), permissions=("reads the findings of this project",), budget=Budget(seconds=240, tokens=60_000))
REPORT_WRITER = AgentSpec(
    name="report_writer", purpose="Writes a summary and sends it once you approve.", steps=(("gather", gather), ("write", write), ("approve", approve)),
    tools=("findings",), permissions=("reads the findings of this project", "sends nothing before you approve"), budget=Budget(seconds=240, tokens=60_000))


class Opinion(BaseModel):
    id: int
    answer: Literal["same", "different", "unsure"]
    reason: str


class Opinions(BaseModel):
    pairs: list[Opinion]


def compare(state: State, box: Toolbox) -> State:
    pairs: list[dict[str, Any]] = box.use("pairs")
    prompt, opinions = load_prompt("matcher"), []
    for start in range(0, len(pairs), 20):
        part = pairs[start:start + 20]
        text = "\n".join(json.dumps({"id": i, "a": p["a"], "b": p["b"]}, ensure_ascii=False) for i, p in enumerate(part))
        system = prompt.render(language=LANGUAGES.get(state.get("language", "en"), "English"))
        answer = box.llm.structured("classify", LLMRequest(system, untrusted(text), prompt_version=prompt.id), Opinions)
        opinions += [{"id": part[o.id]["id"], "answer": o.answer, "reason": o.reason[:300]} for o in answer.pairs if 0 <= o.id < len(part)]
    return {"opinions": opinions}


MATCHER = AgentSpec(
    name="matcher", purpose="Gives an opinion on names that may mean the same item. You decide.", steps=(("compare", compare),),
    tools=("pairs",), permissions=("reads the names waiting for review", "joins nothing by itself"), budget=Budget(seconds=240, tokens=60_000))
