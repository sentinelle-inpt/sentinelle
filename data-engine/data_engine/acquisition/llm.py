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

from ..processing.pipeline import NAME_FIELDS, PRICE_FIELDS

# The processing stage finds values by field name, so the LLM must not invent its own.
TARGET_EXAMPLE = '{"product_name": "Galaxy S26 128 Go", "price_raw": "8 999 MAD"}'
FIELD_RULES = """
Name the fields exactly as follows, whatever the language of the page:
- product_name: name or model of the product
- price_raw: current selling price, as displayed (not the old or crossed-out price)
Add these fields only if the page shows them:
- availability: stock status
- storage: storage capacity
- description: short text about the product
- product_url: link to the product page (type "attribute", attribute "href")
Any other useful field: a short English snake_case name."""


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
    return JsonCssExtractionStrategy.generate_schema(html=html[:60_000], query=query + FIELD_RULES,
                                                     target_json_example=TARGET_EXAMPLE, llm_config=cfg)


def missing_fields(schema: dict) -> list[str]:
    """Essential fields that processing would not find in the rows of this schema."""
    names = {f.get("name") for f in schema.get("baseFields", []) + schema.get("fields", [])}
    return [accepted[0] for accepted in (NAME_FIELDS, PRICE_FIELDS) if not names.intersection(accepted)]
