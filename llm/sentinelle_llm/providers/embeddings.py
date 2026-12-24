"""Embedding providers. Anthropic has no embedding model, so this is a separate choice."""
from __future__ import annotations

from typing import Any, Literal

import httpx

from ..settings import LLMSettings
from ..types import Embedder, LLMDisabled, LLMError

BATCH = 64


class HttpEmbedder:
    def __init__(self, name: str, model: str, url: str, headers: dict[str, str], timeout: float) -> None:
        self.name, self.model, self.url = name, model, url
        self.client = httpx.Client(timeout=timeout, headers=headers, trust_env=False)

    def _body(self, texts: list[str], kind: str) -> dict[str, Any]:
        body: dict[str, Any] = {"model": self.model, "input": texts}
        if self.name == "voyage":
            body["input_type"] = kind
        return body

    def embed(self, texts: list[str], kind: Literal["document", "query"]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), BATCH):
            chunk = texts[i:i + BATCH]
            try:
                r = self.client.post(self.url, json=self._body(chunk, kind))
                r.raise_for_status()
                data = r.json()
            except httpx.HTTPStatusError as e:
                raise LLMError(f"{self.name} refused to compute embeddings ({e.response.status_code}).") from e
            except httpx.HTTPError as e:
                raise LLMError(f"{self.name} could not be reached for embeddings.", retryable=True) from e
            vectors = data["embeddings"] if "embeddings" in data else [
                d["embedding"] for d in sorted(data["data"], key=lambda d: d.get("index") or 0)]
            if len(vectors) != len(chunk):
                raise LLMError(f"{self.name} returned {len(vectors)} embeddings for {len(chunk)} texts.")
            out += vectors
        return out


def get_embedder(s: LLMSettings) -> Embedder:
    provider, _, model = s.embeddings.partition("/")
    if not model:
        raise LLMDisabled("No embedding model is configured (EMBEDDING_MODEL).")
    if provider == "ollama":
        return HttpEmbedder(provider, model, f"{s.ollama_url.rstrip('/')}/api/embed", {}, s.timeout_seconds)
    key, url = {"openai": (s.openai_api_key, "https://api.openai.com/v1/embeddings"),
                "gemini": (s.gemini_api_key, "https://generativelanguage.googleapis.com/v1beta/openai/embeddings"),
                "voyage": (s.voyage_api_key, "https://api.voyageai.com/v1/embeddings")}.get(provider, (None, ""))
    if key is None or not key.get_secret_value():
        raise LLMDisabled(f"The embedding provider '{provider}' is unknown or has no key.")
    return HttpEmbedder(provider, model, url, {"Authorization": f"Bearer {key.get_secret_value()}"}, s.timeout_seconds)
