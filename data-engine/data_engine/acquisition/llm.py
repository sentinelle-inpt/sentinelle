"""Optional LLM access (free options). The pipeline works WITHOUT any LLM.

Set LLM_PROVIDER in .env using LiteLLM "provider/model" names, e.g.
  LLM_PROVIDER=gemini/gemini-2.5-flash    + GEMINI_API_KEY=...   (free tier, Google AI Studio)
  LLM_PROVIDER=ollama/qwen2.5:7b          (100% local & free, needs `ollama serve`)
  LLM_PROVIDER=groq/llama-3.3-70b-versatile + GROQ_API_KEY=...  (free tier)
Model names change often: check the provider's model list before the demo.
"""
from __future__ import annotations

import os

from crawl4ai import JsonCssExtractionStrategy, LLMConfig


def llm_config() -> LLMConfig | None:
    provider = os.getenv("LLM_PROVIDER", "").strip()
    if not provider:
        return None
    token = None
    if provider.startswith("gemini/"):
        token = os.getenv("GEMINI_API_KEY")
    elif provider.startswith("groq/"):
        token = os.getenv("GROQ_API_KEY")
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434") if provider.startswith("ollama/") else None
    return LLMConfig(provider=provider, api_token=token, base_url=base_url)


def generate_css_schema(html: str, query: str) -> dict:
    """Ask the LLM ONCE to write a reusable CSS extraction schema for a page.
    After that, every run uses the schema for free (no LLM call per page)."""
    cfg = llm_config()
    if cfg is None:
        raise RuntimeError("no LLM configured (set LLM_PROVIDER in .env)")
    return JsonCssExtractionStrategy.generate_schema(html=html[:60_000], query=query, llm_config=cfg)
