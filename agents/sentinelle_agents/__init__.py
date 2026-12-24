"""Agents. The backend gives them their tools; they never see the database."""
from .designer import DESIGNER
from .extractor import EXTRACTOR
from .framework import AgentError, AgentSpec, Budget, NeedsApproval, Outcome, State, Toolbox, run_agent
from .planner import PLANNER
from .scout import SCOUT
from .writers import ANALYST, MATCHER, REPORT_WRITER

AGENTS: dict[str, AgentSpec] = {a.name: a for a in (PLANNER, SCOUT, EXTRACTOR, DESIGNER, ANALYST, REPORT_WRITER, MATCHER)}

__all__ = ["AGENTS", "AgentError", "AgentSpec", "Budget", "NeedsApproval", "Outcome", "State", "Toolbox", "run_agent"]
