"""Agents. The backend gives them their tools; they never see the database."""
from .extractor import EXTRACTOR
from .framework import AgentError, AgentSpec, Budget, NeedsApproval, Outcome, State, Toolbox, run_agent
from .planner import PLANNER
from .scout import SCOUT

AGENTS: dict[str, AgentSpec] = {a.name: a for a in (PLANNER, SCOUT, EXTRACTOR)}

__all__ = ["AGENTS", "AgentError", "AgentSpec", "Budget", "NeedsApproval", "Outcome", "State", "Toolbox", "run_agent"]
