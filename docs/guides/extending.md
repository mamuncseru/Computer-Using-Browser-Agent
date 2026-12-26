# Custom Model Clients & Confirmers

`BrowserAgent` and `run_goal()` depend on two small `typing.Protocol`
interfaces rather than concrete classes, making it straightforward to plug in
another vision model provider or a custom approval workflow (such as Slack,
a GUI dialog, or a policy filter).

---

## Implementing a custom `ModelClient`

`browser_agent/llm.py` defines `ModelClient`:

```python
from typing import Any, Protocol
from browser_agent.llm import ModelTurn, TokenUsage, ToolUse

class ModelClient(Protocol):
    def complete(
        self,
        *,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        max_tokens: int,
    ) -> ModelTurn: ...
```

Your implementation receives:

- `system`: the formatted `SYSTEM_PROMPT` with the viewport dimensions.
- `messages`: Anthropic-format conversation history. The initial user turn and
  every `tool_result` contain a text block (URL, title, status) and a base64
  PNG image block (`{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": ...}}`).
- `tools`: the list returned by `actions.tool_schemas()`.
- `max_tokens`: from `AgentConfig.max_tokens` (default `4096`).

Return a `ModelTurn(text, tool_use, assistant_content, usage, stop_reason)`.
Pass your client directly to `run_goal(..., client=my_client)` or
`BrowserAgent(session, my_client, config)`.

---

## Implementing a custom `Confirmer`

`browser_agent/confirm.py` defines `Confirmer`:

```python
from typing import Protocol

class Confirmer(Protocol):
    def confirm(self, description: str) -> bool: ...
```

Built-in implementations:

| Class | Behavior |
| --- | --- |
| `ConsoleConfirmer` | Prompts on stdin (`proceed? [y/N]`); anything other than `y`/`yes` declines |
| `AutoConfirmer` | Always returns `True` (used by `--yes` and `replay()`) |
| `ScriptedConfirmer` | Pops predetermined booleans from `answers` and records every prompt in `asked` |

To enforce a custom policy — for example, automatically approving search forms
while denying anything labeled *Pay* or *Book*:

```python
class PolicyConfirmer:
    BLOCKED = ("pay", "purchase", "book", "checkout")

    def confirm(self, description: str) -> bool:
        low = description.lower()
        return not any(word in low for word in self.BLOCKED)
```

Pass it into `run_goal(..., confirmer=PolicyConfirmer())` or
`BrowserAgent(session, client, config, confirmer=PolicyConfirmer())`. Whenever
`confirm()` returns `False`, the submission is blocked and the denial message
is returned to the model as the tool result.
