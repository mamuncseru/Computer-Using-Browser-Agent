# Computer-Using Browser Agent

[![Docs](https://img.shields.io/badge/docs-mamuncseru.github.io-2563eb)](https://mamuncseru.github.io/Computer-Using-Browser-Agent/)
![Status](https://img.shields.io/badge/status-complete-22c55e)
![Python](https://img.shields.io/badge/python-3.11%2B-3776ab)

Project #4 in the **my_ten_agentic_ai** series: a browser agent that drives real
Chromium through Playwright and decides what to do by looking at **screenshots**
with a vision model (Claude). Give it a natural-language goal, and it browses
the way a person would: look at the page, click, type, scroll, confirm before
submitting forms, and record a replayable trace.

📖 **Documentation:** <https://mamuncseru.github.io/Computer-Using-Browser-Agent/>

## The goal

> Find the 3 cheapest flights PHL → SFO next month and save a comparison table —
> using only screenshots and pixel-coordinate actions, with automatic popup and
> cookie handling, a human gate on form submissions, and a replayable action log.

## What it does

- **Screenshot-based state** — the model sees pixels, not the DOM, so it works on
  any site without site-specific selectors. The viewport is fixed at 1280×800 so
  the model's pixel coordinates map 1:1 onto real mouse clicks.
- **Coordinate actions** — `click`, `type_text`, `press_key`, `scroll`,
  `navigate`, `go_back`, `close_tab`, `wait`, plus `save_result` and `done`.
  Each turn the model gets the current screenshot and calls exactly one action.
- **Popup, dialog & cookie handling** — JS dialogs (`alert`/`confirm`/`prompt`)
  are auto-handled so nothing blocks; new tabs are followed (with `close_tab` to
  back out); a heuristic sweep dismisses cookie/consent banners after
  navigations, preferring reject over accept. Anything the heuristics miss, the
  model handles visually.
- **Human gate on form submissions** — before any click or `Enter` that would
  submit a form (detected via `elementFromPoint` and `document.activeElement`),
  the agent asks for y/n confirmation. A denial is fed back to the model so it
  re-plans instead of retrying. `--yes` bypasses the gate for unattended runs.
- **Replayable action log** — every run writes numbered screenshots
  (`step_000.png` …, `final.png`), `actions.jsonl`, `meta.json`, and
  `artifacts/`. `replay` re-executes a recorded run in Chromium without calling
  the model.
- **Cost tracking** — per-run token usage and USD cost computed from a per-model
  price table (`claude-opus-4-8`, `claude-sonnet-5`).

## Offline verification snapshot

Running `examples/offline_demo.py` exercises the entire pipeline on a local
flight-search site with a scripted model client (no API key required):

| Check | Result |
| --- | --- |
| Offline Playwright test suite (`pytest`) | **30 / 30 passed** |
| Demo goal outcome (`examples/offline_demo.py`) | **SUCCESS (`done`)** in 10 steps |
| Cookie banner sweep | Auto-dismissed via **`reject`** (reject preferred) |
| Form submission gate | Fired for **`Search flights`** before submit |
| Saved artifact | `artifacts/flights_comparison.md` (3 cheapest: DL789 \$175, WN222 \$189, UA123 \$198) |
| Model-free replay | **8 browser actions replayed**, reproduced search submit (`True`), **0 LLM calls** |

See [Results](https://mamuncseru.github.io/Computer-Using-Browser-Agent/results/)
for the full trace and test breakdown.

## Quick start

```bash
git clone https://github.com/mamuncseru/Computer-Using-Browser-Agent.git
cd Computer-Using-Browser-Agent

python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium   # user-level download, no root needed

.venv/bin/pytest                        # 30 offline tests against headless Chromium
.venv/bin/python examples/offline_demo.py
```

### Live runs (requires `ANTHROPIC_API_KEY`)

```bash
export ANTHROPIC_API_KEY=...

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

`run` options: `--url`, `--model` (default `claude-opus-4-8`), `--max-steps`
(default `40`), `--name`, `--runs-dir` (default `runs`), `--yes`,
`--headless` / `--headed`.

## Status

| Phase | Scope | State |
| --- | --- | --- |
| 0 | Scaffold, `.venv`, Chromium install, config | ✅ Done |
| 1 | `BrowserSession` Playwright controller (1280×800 coordinate actions) | ✅ Done |
| 2 | Vision agent loop, `ModelClient` abstraction, token/cost tracking | ✅ Done |
| 3 | JS dialog auto-handling, popup tab tracking, reject-preferred cookie sweep | ✅ Done |
| 4 | Form-submission confirmation gate + denial feedback loop | ✅ Done |
| 5 | Replayable action log (`actions.jsonl`, screenshots, `meta.json`) + `replay()` | ✅ Done |
| 6 | Goal runner (`run_goal`), `save_result` artifacts, `python -m browser_agent` CLI | ✅ Done |
| 7 | End-to-end offline flight demo + documentation | ✅ Done |

All phases are complete. See [ROADMAP.md](ROADMAP.md) for the full build log.

## Layout

```
browser_agent/
  actions.py    10-action tool vocabulary exposed to the vision model
  agent.py      screenshot -> model -> one-action loop, consent & confirmation wrapping
  browser.py    Playwright wrapper: coordinate actions, PageState, popup/dialog/consent handling
  config.py     AgentConfig dataclass (model, 1280x800 viewport, caps, flags)
  confirm.py    Confirmer protocol: ConsoleConfirmer, AutoConfirmer, ScriptedConfirmer
  llm.py        ModelClient protocol: AnthropicClient (with USD cost tracking) + ScriptedClient
  replay.py     re-executes a recorded actions.jsonl without calling the model
  runlog.py     per-run screenshots, actions.jsonl, meta.json, artifacts/
  runner.py     run_goal() orchestration and step/summary formatters
  __main__.py   python -m browser_agent {run,replay} CLI
examples/
  offline_demo.py   local flight site + scripted model exercising the full pipeline
tests/              30 offline Playwright tests across 7 modules
docs/               documentation site sources
```

Each run produces a directory under `runs/<name>/`:

```
runs/<name>/
  meta.json          goal, model, success, usage, cost, start_url, timings
  actions.jsonl      one JSON object per executed step (the replay program)
  step_000.png …     the screenshot the model saw before each step
  final.png          the view after the run ended
  artifacts/…        files the model produced via save_result
```

## Notes

- No `ANTHROPIC_API_KEY` is needed for the tests or the offline demo; live runs
  require one.
- Chromium comes from `playwright install chromium` (user-level, no root).

## Documentation site

```bash
pip install -r requirements-docs.txt
mkdocs serve
```

It deploys to GitHub Pages automatically on every push to `main`.
