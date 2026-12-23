# AI agents: inside the product, and to build it

## Inside the product

| Agent | Where | What it does |
|---|---|---|
| Acquisition multi-agent workflow | `data-engine/data_engine/acquisition/agent.py` | 5 agents on a LangGraph graph: Planner, Safety Guard, Collector, Validator (retry with the other browser), Handoff |
| Plan writer (v2) | `agents/sentinelle_agents/planner.py` | Turns an objective into a plan to review. See [Administration](guide/admin.md) to switch it on. |
| LLM schema writer (v1, retired in v2) | `acquisition/llm.py` | When a page source has no extraction rules, an LLM writes a CSS schema once. The v2 Docker stack no longer passes `LLM_PROVIDER`; Phase 3 replaces it with the LLM gateway. |
| MCP server | `data-engine/mcp_server.py` | Other AI assistants can call `check_url` and `collect` with the same safety rules. Install with `pip install -e "data-engine[agents]"`. |

Free LLM options for the schema writer (model names change often, check before the demo):
`gemini/gemini-2.5-flash` with a key from https://aistudio.google.com/apikey, or `ollama/qwen2.5:7b` with https://ollama.com running locally.
The Gemini free tier may use your data to improve Google's products: do not send anything private.

## To build it (on the shared laptop)

| Tool | Use it for | How to get it |
|---|---|---|
| GitHub Copilot in VS Code | Completions, "explain this", writing tests | Verified students can get it through the GitHub Student Developer Pack: https://education.github.com |
| Claude Code (terminal or VS Code) | Multi-file changes, running tests, fixing CI failures | https://docs.claude.com/en/docs/claude-code |
| Playwright MCP | Let an assistant drive a real browser: explore a site to find selectors (M3), click through the app to find broken flows (M2) | `npx @playwright/mcp@latest`, added as an MCP server in VS Code or Claude Code |
| Crawl4AI schema generator | Write a scraper schema from a page | Built into Morad's (M3) `llm.py` |

Each member signs in to these tools with **their own** account, like Git.

## Rules for using AI on this project

1. **You own every line you push.** Read the diff, run the tests, be able to explain it to the professor without notes.
2. **Tests first when you can:** write the test case from a real example, then let the assistant make it pass.
3. **No secrets in prompts or code.** Keys live in `.env`, which is never committed.
4. **No invented numbers in reports.** An LLM may phrase findings, never produce figures; the numbers come from `AnalysisResult`.
5. **Follow the course's rules on AI assistance**, and say in the final report where AI tools were used.
