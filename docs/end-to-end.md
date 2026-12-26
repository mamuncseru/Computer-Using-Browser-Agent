# End-to-End Guide

Every goal flows through the same loop: capture a 1280×800 viewport screenshot,
ask the `ModelClient` for one tool call, pass risky actions through the
confirmation gate, execute against Chromium via `BrowserSession`, and log the
step so the entire run can be replayed later without the model.

```mermaid
flowchart LR
  A["CLI / run_goal()<br/>runner.py"] --> B["BrowserSession.navigate()<br/>+ dismiss_cookies()"]
  B --> C["PageState<br/>1280×800 PNG + URL + title"]
  C --> D["ModelClient.complete()<br/>AnthropicClient or ScriptedClient"]
  D --> E{"Tool action?"}
  E -->|click / press_key| F["Confirmation Gate<br/>submit_target + Confirmer"]
  F -->|approved| G["BrowserSession action<br/>+ _settle()"]
  F -->|denied| H["Denial note<br/>fed back to model"]
  E -->|type / scroll / nav / tab / wait| G
  E -->|save_result| I["Store artifact<br/>result.artifacts"]
  E -->|done| J["Finalize RunLogger<br/>meta.json + final.png + artifacts/"]
  G --> K["RunLogger.log_step()<br/>actions.jsonl"]
  H --> K
  I --> K
  K --> C
  J -.-> L["replay()<br/>_NoModel + actions.jsonl"]
```

## Module map

| Stage | Module | Key symbols | Responsibility |
| --- | --- | --- | --- |
| Configuration | `browser_agent/config.py` | `AgentConfig`, `VIEWPORT_WIDTH`, `VIEWPORT_HEIGHT` | Model name, `max_steps=40`, `max_tokens=4096`, 1280×800 viewport, `auto_consent`, `auto_confirm`, `settle_timeout` |
| Browser control | `browser_agent/browser.py` | `BrowserSession`, `PageState` | Sync Playwright wrapper, coordinate actions, JS dialog handler, newest-tab tracking, heuristic cookie sweep, form-submit inspection |
| Tool schema | `browser_agent/actions.py` | `tool_schemas()`, `SUBMITTING_ACTIONS` | 10 Anthropic tool definitions (`click`, `type_text`, `press_key`, `scroll`, `navigate`, `go_back`, `close_tab`, `wait`, `save_result`, `done`) |
| Model client | `browser_agent/llm.py` | `ModelClient`, `AnthropicClient`, `ScriptedClient`, `TokenUsage`, `PRICING` | Calls Anthropic Messages API (or replays a script), extracts the first `tool_use`, accumulates token usage and USD cost |
| Safety gate | `browser_agent/confirm.py` | `Confirmer`, `ConsoleConfirmer`, `AutoConfirmer`, `ScriptedConfirmer` | Prompts before form submissions; injectable for unattended or test runs |
| Agent loop | `browser_agent/agent.py` | `BrowserAgent`, `AgentResult`, `StepRecord`, `SYSTEM_PROMPT` | Runs up to `max_steps` turns, handles consent/confirmation wrapping, logs each step |
| Run logging | `browser_agent/runlog.py` | `RunLogger`, `new_run_dir`, `load_actions` | Writes `step_NNN.png`, `final.png`, `actions.jsonl`, `meta.json`, and `artifacts/` |
| Model-free replay | `browser_agent/replay.py` | `replay()`, `ReplayResult`, `ReplayStep` | Loads `actions.jsonl` and `meta.json` and re-executes browser actions with `_NoModel` |
| Orchestration & CLI | `browser_agent/runner.py`, `browser_agent/__main__.py` | `run_goal()`, `format_step()`, `format_summary()`, `main()` | Top-level entry point and `python -m browser_agent {run,replay}` CLI |

---

## Lifecycle of a run

### 1. Entry point and initial consent sweep

`run_goal()` creates a fresh run directory (`runs/run_YYYYMMDD_HHMMSS` unless
`--name` is passed), opens a `BrowserSession` (unless one is injected), navigates
to `start_url` if given, and invokes `BrowserAgent.run()`.

At the start of `BrowserAgent.run()`, if `config.auto_consent` is `True`, the
agent runs `session.dismiss_cookies()` before taking the initial screenshot, so
a cookie banner does not waste a model turn.

### 2. Turn loop (`0 .. max_steps - 1`)

On each step:

1. `RunLogger.log_screenshot(step, state.screenshot)` writes `step_NNN.png`.
2. `ModelClient.complete()` receives `SYSTEM_PROMPT` (parameterized with the
   viewport dimensions), the conversation history, and `actions.tool_schemas()`.
3. `result.usage` accumulates the turn's `TokenUsage`.
4. If the model returns text without a tool call (`turn.tool_use is None`), the
   agent appends `"Please call exactly one action tool to proceed."` and
   continues.
5. Otherwise, `BrowserAgent._execute()` dispatches the tool call:
   - `done` terminates the loop and sets `result.success` and `result.summary`.
   - `save_result` stores `result.artifacts[filename] = content` in memory
     (written to `artifacts/` at finalization).
   - `click` and `press_key` are checked by the confirmation gate unless
     `config.auto_confirm` is `True`.
   - Browser actions execute on `BrowserSession`, which waits for `load`, pumps
     Playwright's event loop (`wait_for_timeout(200)`), and reconciles
     `context.pages` to follow any newly opened tab.
6. The step is recorded as a `StepRecord`, appended to `actions.jsonl`, and
   passed to `on_step(record)` if provided.
7. A fresh `PageState` screenshot is captured and sent back to the model as a
   `tool_result` content block containing both text (`Result of <action>: ...`,
   URL, title) and the base64 PNG image.

### 3. Finalization

When `done` is called (or `max_steps` is reached), `_finalize()` writes:

- `final.png` — the viewport after the final step.
- `artifacts/<basename>` — every file saved via `save_result` (using
  `Path(filename).name` to guard against path traversal).
- `meta.json` — `goal`, `model`, `start_url`, `success`, `summary`,
  `stopped_reason`, `steps`, `usage`, `cost_usd`, `artifacts`, `started_at`,
  and `finished_at`.

### 4. Replaying a recorded run

```bash
.venv/bin/python -m browser_agent replay runs/<name>
```

`replay()` reads `meta.json` to recover `start_url` and `actions.jsonl` to
recover the step sequence. It navigates to `start_url`, then dispatches every
recorded browser action through `agent._execute_browser_action()`, stopping at
`done` and skipping `save_result`. The model client is `_NoModel`, which raises
`RuntimeError` if called, guaranteeing zero LLM calls during replay.
