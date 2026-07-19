# computer_using_or_browser_agent

Project #4 in the **my_ten_agentic_ai** series: a browser agent that drives real
Chromium through Playwright and decides what to do by looking at **screenshots**
with a vision model (Claude). Give it a goal like

> find the 3 cheapest flights PHL → SFO next month and save a comparison table

and it browses the way a person would: look at the page, click, type, scroll.

Key properties:

- **Screenshot-based state** — the model sees pixels, not the DOM, so it works on
  any site without site-specific selectors.
- **Coordinate actions** — click / type / scroll / navigate, computer-use style.
- **Popup & cookie-banner handling** — heuristics dismiss the common ones
  automatically; the model deals with the rest visually.
- **Human gate on form submissions** — nothing gets submitted without a y/n
  confirmation (unless you pass `--yes`).
- **Replayable action log** — every run writes `actions.jsonl` + per-step
  screenshots; `replay` re-executes a run in the browser without the model.

Status: under construction — see [ROADMAP.md](ROADMAP.md) for the phase plan.

## Setup

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium   # user-level download, no root needed
export ANTHROPIC_API_KEY=...            # required for live runs only
```

## Tests

All tests run offline (fake model client + local HTML pages):

```bash
.venv/bin/pytest
```
