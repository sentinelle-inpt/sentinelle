"""Rule writer: one stored page -> extraction rules, tried on that page, then approved by a person."""
from __future__ import annotations

import json
from typing import Literal, Optional

from pydantic import BaseModel

from sentinelle_llm import LLMRequest, load_prompt, untrusted

from .framework import AgentError, AgentSpec, Budget, NeedsApproval, State, Toolbox

TRIES = 3


class DraftRule(BaseModel):
    name: str
    selector: Optional[str]
    type: Literal["text", "attribute"]
    attribute: Optional[str]


class RulesDraft(BaseModel):
    base_selector: str
    fields: list[DraftRule]


def fetch(state: State, box: Toolbox) -> State:
    page = box.use("read_page", source_id=state["source_id"])
    return {"html": page["html"], "sample_key": page["key"]}


def write(state: State, box: Toolbox) -> State:
    prompt, wanted, problem = load_prompt("extraction"), state["attributes"], ""
    for _ in range(TRIES):
        ask = f"Fields wanted:\n{json.dumps(wanted, ensure_ascii=False)}\n{problem}\nPage:\n{untrusted(state['html'])}"
        draft = box.llm.structured("extract", LLMRequest(prompt.text, ask, prompt_version=prompt.id), RulesDraft)
        trial = box.use("try_rules", rules=draft.model_dump(), key=state["sample_key"])
        if not trial["problems"]:
            return {"html": None, "rules": trial["rules"], "sample": trial["rows"][:5], "items": trial["items"], "filled": trial["filled"]}
        problem = "Your previous rules failed on the page: " + "; ".join(trial["problems"])
    raise AgentError(f"No working rules were found after {TRIES} attempts. {problem}")


def approve(state: State, box: Toolbox) -> State:
    if box.decision is None:
        raise NeedsApproval("Use these extraction rules?", {k: state[k] for k in ("rules", "sample", "items", "filled", "source_id")})
    return {"approved": bool(box.decision.get("approved"))}


EXTRACTOR = AgentSpec(
    name="extractor", purpose="Writes the rules that read a page, tries them, and waits for your approval.",
    steps=(("fetch", fetch), ("write", write), ("approve", approve)), tools=("read_page", "try_rules"),
    permissions=("reads one approved page", "cannot change a source before you approve"), budget=Budget(seconds=600, tokens=200_000))
