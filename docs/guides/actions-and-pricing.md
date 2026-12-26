# Action Vocabulary & Cost Tracking

This reference lists all 10 tools exposed to the model in
`browser_agent/actions.py` and the per-model pricing table in
`browser_agent/llm.py`.

---

## Action vocabulary

Every turn, the vision model calls exactly one of these tools:

| Tool | Required parameters | Optional parameters | Confirmation gate? | Notes |
| --- | --- | --- | --- | --- |
| `click` | `x` (0–1279), `y` (0–799) | `reason` | Yes (if target submits a form) | Maps 1:1 to `page.mouse.click(x, y)` |
| `type_text` | `text` | `clear` (`bool`), `reason` | No | Types into the currently focused element; `clear=True` sends `ControlOrMeta+a` then `Delete` |
| `press_key` | `key` | `reason` | Yes (if `Enter` in a form `<input>`) | E.g. `"Enter"`, `"Tab"`, `"Escape"`, `"ArrowDown"`, `"PageDown"` |
| `scroll` | `dy` | `reason` | No | Vertical wheel scroll at viewport center (`+` down, `-` up; `~600` ≈ one screen) |
| `navigate` | `url` | `reason` | No | Calls `page.goto(url, wait_until="load")`, then runs `dismiss_cookies()` if `auto_consent=True` |
| `go_back` | — | `reason` | No | Navigates back in history, then runs `dismiss_cookies()` if `auto_consent=True` |
| `close_tab` | — | `reason` | No | Closes the current tab and returns to the newest remaining live tab (no-op if only one tab is open) |
| `wait` | — | `seconds` (1–15, default 2), `reason` | No | Sleeps up to `15.0` seconds before taking the next screenshot |
| `save_result` | `filename`, `content` | `reason` | No | Stores an artifact in memory; written to `<run_dir>/artifacts/<basename>` on finalization |
| `done` | `summary` | `success` (`bool`, default `True`) | No | Terminates the loop and finalizes the run log |

---

## Token usage & USD cost tracking

`TokenUsage` in `browser_agent/llm.py` tracks four counters per turn and
accumulates them across the run:

- `input`: input tokens
- `output`: output tokens
- `cache_read`: prompt-cache read tokens
- `cache_write`: prompt-cache creation tokens

`TokenUsage.cost_usd(model)` looks up `model` in `PRICING` (USD per 1M tokens):

| Model | Input | Output | Cache read | Cache write |
| --- | ---: | ---: | ---: | ---: |
| `claude-opus-4-8` | \$5.00 | \$25.00 | \$0.50 | \$6.25 |
| `claude-sonnet-5` | \$3.00 | \$15.00 | \$0.30 | \$3.75 |

If a model is not in `PRICING`, `cost_usd(model)` returns `0.0` without raising.
The computed cost is printed by `format_summary()` and written to `meta.json`
as `cost_usd` (rounded to 6 decimal places).
