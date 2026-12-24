"""Claude, through the official SDK."""
from __future__ import annotations

from typing import Any

import anthropic
from pydantic import BaseModel

from ..types import InvalidOutput, LLMError, LLMRequest, Passage, Raw, Segment, Usage

BETAS = ["server-side-fallback-2026-07-01"]


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str, timeout: float) -> None:
        # Without a key, the SDK looks for the other standard credentials of this machine.
        self.client = anthropic.Anthropic(api_key=api_key or None, timeout=timeout, max_retries=2)

    def _create(self, model: str, req: LLMRequest, content: Any, **output: Any) -> Any:
        # No temperature: current Claude models refuse it, depth is controlled with effort.
        create: Any = self.client.beta.messages.create       # the request is built from plain dictionaries
        try:
            r = create(
                model=model, max_tokens=req.max_tokens, system=req.system,
                messages=[{"role": "user", "content": content}],
                output_config={"effort": req.effort, **output},
                betas=BETAS, fallbacks="default")            # a refused request is retried on another Claude model
        except anthropic.AuthenticationError as e:
            raise LLMError("Claude refused the API key. Check ANTHROPIC_API_KEY.") from e
        except anthropic.PermissionDeniedError as e:
            raise LLMError("This API key may not use the chosen Claude model.") from e
        except anthropic.NotFoundError as e:
            raise LLMError(f"Claude does not know the model '{model}'.") from e
        except anthropic.RateLimitError as e:
            raise LLMError("Claude's rate limit is reached. Try again in a minute.", retryable=True) from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"Claude answered with an error ({e.status_code}).", retryable=e.status_code >= 500) from e
        except anthropic.APIConnectionError as e:
            raise LLMError("Claude could not be reached.", retryable=True) from e
        except (TypeError, ValueError) as e:                  # no credentials at all
            raise LLMError("No Claude credentials were found. Set ANTHROPIC_API_KEY.") from e
        if r.stop_reason == "refusal":
            raise LLMError("The model declined this request.")
        return r

    @staticmethod
    def _usage(r: Any) -> Usage:
        cached = r.usage.cache_read_input_tokens or 0
        written = r.usage.cache_creation_input_tokens or 0
        return Usage(r.usage.input_tokens + written, r.usage.output_tokens, cached)

    def structured(self, model: str, req: LLMRequest, schema: type[BaseModel]) -> Raw:
        r = self._create(model, req, req.user,
                         format={"type": "json_schema", "schema": anthropic.transform_schema(schema)})
        text = next((b.text for b in reversed(r.content) if b.type == "text"), "")
        if r.stop_reason != "end_turn" or not text:
            error = InvalidOutput(f"the answer was not complete ({r.stop_reason})")
            error.usage = self._usage(r)  # type: ignore[attr-defined]     # it is billed anyway
            raise error
        return Raw(text, self._usage(r), r.model)

    def cited(self, model: str, req: LLMRequest, passages: list[Passage]) -> Raw:
        documents = [{"type": "document", "title": (p.title or p.id)[:200], "citations": {"enabled": True},
                      "source": {"type": "content", "content": [{"type": "text", "text": p.text}]}} for p in passages]
        r = self._create(model, req, [*documents, {"type": "text", "text": req.user}])
        segments = tuple(
            Segment(b.text, tuple(dict.fromkeys(passages[c.document_index].id for c in b.citations or []
                                                if 0 <= c.document_index < len(passages))))
            for b in r.content if b.type == "text")
        return Raw("".join(s.text for s in segments), self._usage(r), r.model, segments)
