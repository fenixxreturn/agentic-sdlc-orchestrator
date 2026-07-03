"""LLM client abstraction: real Anthropic client + deterministic scripted stub."""

from __future__ import annotations

import os
from typing import Protocol


class LLMClient(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class AnthropicClient:
    """Real client backed by the anthropic SDK. Needs ANTHROPIC_API_KEY."""

    def __init__(self, model: str | None = None):
        import anthropic  # imported lazily so offline tests never need it

        kwargs = {}
        base_url = os.environ.get("ANTHROPIC_BASE_URL")
        if base_url:
            kwargs["base_url"] = base_url
        self._client = anthropic.Anthropic(**kwargs)
        self.model = model or os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-8")

    def complete(self, system: str, user: str) -> str:
        msg = self._client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(b.text for b in msg.content if b.type == "text")


class ScriptedClient:
    """Returns queued canned responses, in order.

    # ponytail: scripted LLM lets the graph be tested without burning tokens;
    # swap AnthropicClient for prod.
    """

    def __init__(self, responses: list[str]):
        self._responses = list(responses)
        self.calls: list[tuple[str, str]] = []  # (system, user) per call, for assertions

    def complete(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        if not self._responses:
            raise RuntimeError("ScriptedClient ran out of queued responses")
        return self._responses.pop(0)
