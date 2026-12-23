"""Web search for the Source Scout: Brave Search API, an official and paid service. Without a key there is no search."""
from __future__ import annotations

from typing import Any

import httpx

from sentinelle_agents import AgentError

from .core.config import settings

URL = "https://api.search.brave.com/res/v1/web/search"


def web_search(query: str, country: str | None = None) -> list[dict[str, Any]]:
    if not settings.search_api_key:
        return []
    params: dict[str, Any] = {"q": query[:400], "count": 20}
    if country in SUPPORTED:
        params["country"] = country
    try:
        r = httpx.get(URL, params=params, timeout=20, headers={"X-Subscription-Token": settings.search_api_key, "Accept": "application/json"})
        r.raise_for_status()
        results = (r.json().get("web") or {}).get("results") or []
    except (httpx.HTTPError, ValueError) as e:
        raise AgentError(f"The search service did not answer ({type(e).__name__}).") from e
    return [{"title": str(x.get("title", ""))[:200], "url": x["url"], "description": str(x.get("description", ""))[:300]}
            for x in results if str(x.get("url", "")).startswith(("http://", "https://"))]


# Countries the service accepts as a filter; for the others the query itself carries the country.
SUPPORTED = {"AR", "AU", "AT", "BE", "BR", "CA", "CL", "DK", "FI", "FR", "DE", "HK", "IN", "ID", "IT", "JP", "KR", "MY", "MX", "NL",
             "NZ", "NO", "CN", "PL", "PT", "PH", "RU", "SA", "ZA", "ES", "SE", "CH", "TW", "TR", "GB", "US"}
