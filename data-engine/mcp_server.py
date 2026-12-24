"""MCP server (owner: P3): lets other AI agents (Claude, Copilot, Cursor...) call the
acquisition agent as a tool, with the same safety rules.

    python data-engine/mcp_server.py
Client config:
    {"mcpServers": {"sentinelle-acquisition": {"command": "python",
       "args": ["C:/sentinelle-team/P3/sentinelle/data-engine/mcp_server.py"]}}}
"""
from __future__ import annotations

import contextlib
import json
import sys
from uuid import uuid4

try:  # MCP Python SDK v2
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # SDK v1
    from mcp.server.fastmcp import FastMCP

from data_engine.acquisition import run_acquisition_async
from data_engine.common.storage import LocalStorage
from sentinelle_contracts import SourceSpec, UnsafeURLError, validate_url

mcp = FastMCP("sentinelle-acquisition")


@mcp.tool()
def check_url(url: str) -> str:
    """Is this URL safe to collect (SSRF policy)? Returns 'ok' or the reason it is refused."""
    try:
        validate_url(url)
        return "ok"
    except UnsafeURLError as e:
        return f"refused: {e}"


@mcp.tool()
async def collect(sources_json: str, objective: str = "") -> str:
    """Run the 5-agent acquisition on sources: JSON list of {name, url, source_type, competitor?,
    extraction_schema?, wait_for?}. Returns per-source status and the first records."""
    specs = [SourceSpec(source_id=uuid4(), **s) for s in json.loads(sources_json)]
    with contextlib.redirect_stdout(sys.stderr):           # stdout is reserved for the MCP protocol
        out = await run_acquisition_async(specs, execution_id=uuid4(), project_id=uuid4(), config_version=1,
                                          storage=LocalStorage("./mcp-storage"), objective=objective)
    return json.dumps({"tasks": [{"source": t.source_name, "status": t.status.value, "records": t.records,
                                  "error": t.error} for t in out.tasks],
                       "sample": [r.fields for r in out.records[:10]]}, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run()
