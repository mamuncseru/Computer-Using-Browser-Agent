"""Model-client abstraction with per-turn cost tracking.

The agent talks to a ``ModelClient``. ``AnthropicClient`` wraps the real SDK;
tests inject a scripted fake. Either way a turn comes back as a ``ModelTurn``
with the assistant content (to append verbatim to history), the single tool call
the agent should execute, and token usage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

# USD per 1M tokens. Only models we actually run need entries.
PRICING = {
    "claude-opus-4-8": {"input": 5.0, "output": 25.0, "cache_read": 0.5, "cache_write": 6.25},
    "claude-sonnet-5": {"input": 3.0, "output": 15.0, "cache_read": 0.3, "cache_write": 3.75},
}


@dataclass
class TokenUsage:
    input: int = 0
    output: int = 0
    cache_read: int = 0
    cache_write: int = 0

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            self.input + other.input,
            self.output + other.output,
            self.cache_read + other.cache_read,
            self.cache_write + other.cache_write,
        )

    def as_dict(self) -> dict[str, int]:
        return {
            "input": self.input,
            "output": self.output,
            "cache_read": self.cache_read,
            "cache_write": self.cache_write,
        }

    def cost_usd(self, model: str) -> float:
        rates = PRICING.get(model)
        if rates is None:
            return 0.0
        return (
            self.input * rates["input"]
            + self.output * rates["output"]
            + self.cache_read * rates["cache_read"]
            + self.cache_write * rates["cache_write"]
        ) / 1_000_000


@dataclass
class ToolUse:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class ModelTurn:
    text: str
    tool_use: ToolUse | None
    # Raw assistant content blocks, appended to history verbatim so the next
    # request echoes the tool_use and thinking blocks correctly.
    assistant_content: list[dict[str, Any]]
    usage: TokenUsage
    stop_reason: str


class ModelClient(Protocol):
    def complete(
        self,
        *,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        max_tokens: int,
    ) -> ModelTurn: ...


def _parse_content(content: list[Any]) -> tuple[str, ToolUse | None, list[dict]]:
    """Split SDK content blocks into (visible text, first tool call, raw dicts)."""
    text_parts: list[str] = []
    tool_use: ToolUse | None = None
    raw: list[dict] = []
    for block in content:
        btype = getattr(block, "type", None) or block.get("type")
        if btype == "text":
            txt = getattr(block, "text", None) or block.get("text", "")
            text_parts.append(txt)
            raw.append({"type": "text", "text": txt})
        elif btype == "tool_use":
            tid = getattr(block, "id", None) or block.get("id")
            name = getattr(block, "name", None) or block.get("name")
            inp = getattr(block, "input", None)
            if inp is None:
                inp = block.get("input", {})
            if tool_use is None:  # honour only the first tool call
                tool_use = ToolUse(id=tid, name=name, input=dict(inp))
            raw.append({"type": "tool_use", "id": tid, "name": name, "input": dict(inp)})
    return "\n".join(text_parts).strip(), tool_use, raw


class AnthropicClient:
    """Wraps ``anthropic.Anthropic`` and records cumulative usage."""

    def __init__(self, model: str, client: Any = None):
        if client is None:
            import anthropic

            client = anthropic.Anthropic()
        self._client = client
        self.model = model
        self.total_usage = TokenUsage()

    def complete(self, *, system, messages, tools, max_tokens) -> ModelTurn:
        resp = self._client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            tools=tools,
            messages=messages,
        )
        u = resp.usage
        usage = TokenUsage(
            input=getattr(u, "input_tokens", 0) or 0,
            output=getattr(u, "output_tokens", 0) or 0,
            cache_read=getattr(u, "cache_read_input_tokens", 0) or 0,
            cache_write=getattr(u, "cache_creation_input_tokens", 0) or 0,
        )
        self.total_usage = self.total_usage + usage
        text, tool_use, raw = _parse_content(resp.content)
        return ModelTurn(
            text=text,
            tool_use=tool_use,
            assistant_content=raw,
            usage=usage,
            stop_reason=getattr(resp, "stop_reason", "end_turn"),
        )


@dataclass
class ScriptedClient:
    """A fake ``ModelClient`` for offline tests and the demo.

    ``script`` is a list of ``(text, action_name, action_input)`` tuples; each
    call returns the next one as a tool call. When the script is exhausted it
    emits a ``done`` action so loops always terminate.
    """

    script: list[tuple[str, str, dict]]
    per_turn_usage: TokenUsage = field(default_factory=lambda: TokenUsage(input=1000, output=50))
    calls: int = 0
    seen_messages: list[list[dict]] = field(default_factory=list)

    def complete(self, *, system, messages, tools, max_tokens) -> ModelTurn:
        # Shallow-copy so each snapshot reflects history length at this call
        # (the agent appends new messages but never mutates existing ones).
        self.seen_messages.append(list(messages))
        if self.calls < len(self.script):
            text, name, inp = self.script[self.calls]
        else:
            text, name, inp = ("Script exhausted.", "done", {"summary": "done", "success": True})
        self.calls += 1
        tool_id = f"toolu_fake_{self.calls}"
        raw = []
        if text:
            raw.append({"type": "text", "text": text})
        raw.append({"type": "tool_use", "id": tool_id, "name": name, "input": inp})
        return ModelTurn(
            text=text,
            tool_use=ToolUse(id=tool_id, name=name, input=inp),
            assistant_content=raw,
            usage=self.per_turn_usage,
            stop_reason="tool_use",
        )
