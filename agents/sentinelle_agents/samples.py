"""Recorded answers of a model, for tests without a key."""
from typing import Any


def plan_draft() -> dict[str, Any]:
    why = {"reason": "Named in the objective", "confidence": "high"}
    return {
        "project_name": "Laptops in Morocco and France", "industry": "Consumer electronics",
        "scope": {**why, "countries_iso2": ["ma", "fr"], "languages_iso639": ["fr"], "currency_iso4217": "MAD",
                  "timezone_iana": "Africa/Casablanca", "last_days": 180},
        "entity": {**why, "key": "laptop", "label": "Laptop", "variant_on": ["ram"], "ignore_words": ["laptop", "pc"],
                   "attributes": [
                       {"key": "model", "label": "Model", "type": "string", "is_metric": False, "units": []},
                       {"key": "price", "label": "Price", "type": "money", "is_metric": True, "units": []},
                       {"key": "ram", "label": "Memory", "type": "quantity", "is_metric": True,
                        "units": [{"written_as": "Go", "unit": "GB"}, {"written_as": "GB", "unit": "GB"}]}]},
        "competitors": [{**why, "name": "Shop A", "website": "https://shop-a.example"},
                        {**why, "name": "Shop B", "website": None}],
        "sources": [{**why, "name": "Shop A laptops", "url": "https://example.com/laptops", "type": "static_page",
                     "competitor": "Shop A", "country_iso2": "MA"},
                    {**why, "name": "Shop A press", "url": "https://example.com/rss", "type": "rss_feed",
                     "competitor": "Shop A", "country_iso2": None}],
        "news_queries": [{**why, "query": "laptop promotion Morocco", "language_iso639": "fr", "country_iso2": "MA"}],
        "keywords": [{**why, "text": "promotion"}],
        "kpis": [{**why, "label": "Average price", "metric": "price", "aggregation": "avg"}],
        "analyses": [{**why, "module": "competitor_comparison"}, {**why, "module": "price_monitoring"}],
        "charts": [{**why, "title": "Price by competitor", "chart": "bar", "metric": "price", "aggregation": "avg",
                    "by": ["competitor"]}],
        "schedule": {**why, "frequency": "daily", "hour": 6},
        "warnings": ["Price history starts at the first run."]}
