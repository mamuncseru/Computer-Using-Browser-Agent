# computer_using_or_browser_agent

Project #4 in the **my_ten_agentic_ai** series: a browser agent that drives real
Chromium through Playwright and decides what to do by looking at **screenshots**
with a vision model (Claude). Give it a goal like

> find the 3 cheapest flights PHL → SFO next month and save a comparison table

and it browses the way a person would: look at the page, click, type, scroll.

## What it does

- **Screenshot-based state** — the model sees pixels, not the DOM, so it works on
  any site without site-specific selectors. The viewport is a fixed 1280×800 so
  the model's pixel coordinates map 1:1 onto real mouse clicks.
- **Coordinate actions** — `click` / `type_text` / `press_key` / `scroll` /
  `navigate` / `go_back` / `close_tab` / `wait`, plus `save_result` and `done`.
  Each turn the model gets the current screenshot and calls exactly one action.
- **Popup, dialog & cookie handling** — JS dialogs (`alert`/`confirm`) are
  auto-handled so nothing blocks; new tabs are followed (with `close_tab` to back
  out); a heuristic sweep dismisses cookie/consent banners after navigations,
  preferring "reject". Anything the heuristics miss, the model handles visually.
- **Human gate on form submissions** — before any click or Enter that would
  submit a form, the agent asks for a y/n confirmation. A denial is fed back to
  the model so it re-plans instead of retrying. `--yes` bypasses the gate for
  unattended runs.
- **Replayable action log** — every run writes numbered screenshots,
  `actions.jsonl`, and `meta.json`. `replay` re-executes a recorded run in the
  browser without calling the model.
- **Cost tracking** — per-run token usage and USD cost, from a per-model price
  table.

## Setup

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium   # user-level download, no root needed
export ANTHROPIC_API_KEY=...            # required for live runs only
```

## Try it offline (no API key)

A scripted model drives a local flight-search site through the whole pipeline —
cookie dismissal, the confirmation gate, a saved comparison table, and replay:

```bash
.venv/bin/python examples/offline_demo.py
```

## Live runs

```bash
# Run a goal starting from a URL
.venv/bin/python -m browser_agent run \
  "find the 3 cheapest flights PHL to SFO next month and save a comparison table" \
  --url "https://www.google.com/travel/flights"

# Watch the browser instead of running headless
.venv/bin/python -m browser_agent run "…" --url "…" --headed

# Unattended: auto-confirm form submissions
.venv/bin/python -m browser_agent run "…" --url "…" --yes

# Re-execute a recorded run without the model
.venv/bin/python -m browser_agent replay runs/run_20260724_101500
```

`run` options: `--url`, `--model` (default `claude-opus-4-8`), `--max-steps`,
`--name`, `--runs-dir`, `--yes`, `--headed`. Each run produces a directory:

```
runs/<name>/
  meta.json          goal, model, success, usage, cost, start_url, timings
  actions.jsonl      one JSON object per executed step (the replay program)
  step_000.png …     the screenshot the model saw before each step
  final.png          the view after the run ended
  artifacts/…        files the model produced via save_result
```

## Architecture

| Module | Responsibility |
|---|---|
| `browser.py` | Playwright wrapper: coordinate actions, `PageState` screenshots, popup/dialog/consent handling |
| `actions.py` | The action vocabulary exposed to the model as tools |
| `llm.py` | `ModelClient` abstraction — real `AnthropicClient` (with cost tracking) and a `ScriptedClient` for offline runs |
| `confirm.py` | `Confirmer` implementations for the submission gate (console / auto / scripted) |
| `agent.py` | The screenshot → model → one-action loop; consent sweep and confirmation gate wrapping |
| `runlog.py` | Per-run screenshots, `actions.jsonl`, `meta.json` |
| `replay.py` | Re-executes a recorded run without the model |
| `runner.py` | `run_goal` orchestration + output formatting |
| `__main__.py` | `run` / `replay` CLI |

The model client and the browser session are both injectable, which is how the
entire pipeline is tested and demoed offline.

## Tests

All tests run offline (a scripted model client + local HTML pages; the demo runs
in a subprocess):

```bash
.venv/bin/pytest
```

## Notes

- No `ANTHROPIC_API_KEY` is needed for the tests or the offline demo; live runs
  require one.
- Chromium comes from `playwright install chromium` (user-level, no root).

See [ROADMAP.md](ROADMAP.md) for the phase-by-phase build.
