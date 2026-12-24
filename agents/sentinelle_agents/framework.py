"""The agent runtime. An agent is a list of steps, compiled to a LangGraph graph.

The runtime, not the prompt, enforces: which tools an agent may use, how much it may spend and how long it may run.
State is plain JSON and is handed to the caller after every step, so a run survives a restart. A step that needs a
person ends the run as "waiting"; the caller starts it again with the decision.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, TypedDict

from langgraph.graph import END, START, StateGraph

from sentinelle_llm import BudgetExceeded, CallRecord, Gateway

State = dict[str, Any]


class AgentError(RuntimeError):
    """A problem the user can understand."""


class NeedsApproval(Exception):
    """Raised by a step: stop here until a person answers."""

    def __init__(self, question: str, payload: dict[str, Any]) -> None:
        super().__init__(question)
        self.question, self.payload = question, payload


class Log(Protocol):
    def __call__(self, kind: str, name: str, detail: dict[str, Any]) -> None: ...


@dataclass(frozen=True)
class Budget:
    seconds: int = 300
    tokens: int = 200_000


@dataclass(frozen=True)
class AgentSpec:
    name: str
    purpose: str
    steps: tuple[tuple[str, Callable[[State, Toolbox], State]], ...]
    tools: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()           # shown to the user: what it may read, write or contact
    budget: Budget = field(default_factory=Budget)


class Toolbox:
    """All that a step can reach."""

    def __init__(self, spec: AgentSpec, tools: dict[str, Callable[..., Any]], llm: Gateway | None, log: Log,
                 max_cost: float, decision: dict[str, Any] | None = None) -> None:
        self.spec, self._tools, self._llm, self.log = spec, tools, llm, log
        self.started, self.max_cost, self.decision = time.monotonic(), max_cost, decision
        self.tokens, self.cost = 0, 0.0
        if llm is not None:
            llm.on_call = self._count

    def _count(self, call: CallRecord) -> None:
        self.tokens += call.usage.input_tokens + call.usage.output_tokens
        self.cost += call.cost_usd or 0
        self.log("llm", call.task, {"model": f"{call.provider}/{call.model}", "prompt": call.prompt_version,
                                    "tokens": call.usage.input_tokens + call.usage.output_tokens,
                                    "cost_usd": call.cost_usd, "ms": call.duration_ms, "status": call.status})

    def check(self) -> None:
        if time.monotonic() - self.started > self.spec.budget.seconds:
            raise AgentError(f"The agent stopped after {self.spec.budget.seconds} seconds, its time limit.")
        if self.tokens >= self.spec.budget.tokens:
            raise BudgetExceeded(f"The agent stopped at its limit of {self.spec.budget.tokens:,} tokens.")
        if self.cost and self.cost >= self.max_cost:
            raise BudgetExceeded(f"The agent stopped at its spending limit (${self.max_cost:.2f}).")

    @property
    def llm(self) -> Gateway:
        self.check()
        if self._llm is None:
            raise AgentError("This agent has no access to a language model.")
        return self._llm

    def use(self, tool: str, **arguments: Any) -> Any:
        if tool not in self.spec.tools:
            raise PermissionError(f"agent {self.spec.name} is not allowed to use '{tool}'")
        self.check()
        started = time.monotonic()
        shown = {k: v if isinstance(v, (int, float, bool)) else str(v)[:200] for k, v in arguments.items()}
        try:
            out = self._tools[tool](**arguments)
        except Exception as e:
            self.log("error", tool, {"arguments": shown, "error": f"{type(e).__name__}: {e}"[:300]})
            raise
        self.log("tool", tool, {"arguments": shown, "ms": int((time.monotonic() - started) * 1000)})
        return out


class _Graph(TypedDict):
    data: State
    next: str


@dataclass
class Outcome:
    status: Literal["done", "waiting", "failed"]
    state: State
    question: str = ""
    payload: dict[str, Any] = field(default_factory=dict)
    error: str = ""


def run_agent(spec: AgentSpec, state: State, box: Toolbox, save: Callable[[State], None] = lambda s: None) -> Outcome:
    names = [n for n, _ in spec.steps]
    last: State = dict(state)

    def node(index: int) -> Callable[[_Graph], _Graph]:
        name, step = spec.steps[index]

        def run(g: _Graph) -> _Graph:
            nonlocal last
            box.check()
            box.log("step", name, {})
            data = {**g["data"], **step(dict(g["data"]), box)}
            box.decision = None                             # an answer is used once
            following = names[index + 1] if index + 1 < len(names) else END
            last = {**data, "_at": following}
            save(last)
            return {"data": data, "next": following}
        return run

    graph: Any = StateGraph(_Graph)
    for i, name in enumerate(names):
        graph.add_node(name, node(i))
        graph.add_edge(name, names[i + 1] if i + 1 < len(names) else END)
    at = state.get("_at", names[0])
    graph.add_conditional_edges(START, lambda _: at, [*names, END])
    try:
        graph.compile().invoke({"data": {k: v for k, v in state.items() if k != "_at"}, "next": at})
    except NeedsApproval as e:
        return Outcome("waiting", last, e.question, e.payload)
    except (AgentError, PermissionError) as e:
        return Outcome("failed", last, error=str(e))
    return Outcome("done", last)
