"""Agents. The backend gives them their tools; they never see the database."""
from .framework import AgentError, AgentSpec, Budget, NeedsApproval, Outcome, State, Toolbox, run_agent
from .planner import PLANNER

AGENTS: dict[str, AgentSpec] = {a.name: a for a in (PLANNER,)}

__all__ = ["AGENTS", "AgentError", "AgentSpec", "Budget", "NeedsApproval", "Outcome", "State", "Toolbox", "run_agent"]
