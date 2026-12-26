# Getting Started

This page takes you from a fresh clone to running all 30 offline Playwright tests
and the end-to-end offline flight-search demo. Nothing here needs an Anthropic
API key or root privileges.

---

## Requirements

- **Python 3.11 or later** (developed and tested on Python 3.11).
- Dependencies in `requirements.txt`: `anthropic`, `playwright`, `pydantic`,
  and `pytest`.
- A user-level Playwright Chromium binary (`playwright install chromium`).
- `ANTHROPIC_API_KEY` in the environment **only** for live runs against Claude.

## Install

```bash
git clone https://github.com/mamuncseru/Computer-Using-Browser-Agent.git
cd Computer-Using-Browser-Agent

python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium   # user-level download, no root needed
```

`browser_agent` is imported directly from the repository root, so running
commands with `.venv/bin/python` or `.venv/bin/pytest` from the project root
requires no editable install.

---

## Step 1: Run the offline test suite

```bash
.venv/bin/pytest -q
```

You should see **30 passed** (about 35 seconds, because tests drive a real
headless Chromium instance via Playwright):

```text
..............................                                           [100%]
30 passed in 35.38s
```

Every test runs offline against local `file://` HTML pages generated in
`tmp_path`, using `ScriptedClient` and `ScriptedConfirmer` in place of live API
calls and stdin prompts.

## Step 2: Run the offline flight-search demo

```bash
.venv/bin/python examples/offline_demo.py
```

The demo spins up a local HTML flight-search site (`SkyFinder`), drives it with
a scripted model through the full `run_goal()` pipeline, and then replays the
recorded action log without the model:

```text
======================================================================
OFFLINE DEMO — scripted model, no API key required
======================================================================
Site:  file:///tmp/browser_agent_demo_06h04e57/flights.html

-- Running the agent (screenshot -> action loop) --
  [00] click(x=124, y=101) -> clicked (124, 101)
  [01] type_text(text='PHL') -> typed 3 chars
  [02] click(x=329, y=101) -> clicked (329, 101)
  [03] type_text(text='SFO') -> typed 3 chars
  [04] click(x=535, y=101) -> clicked (535, 101)
  [05] type_text(text='2026-08-15') -> typed 10 chars

  >> CONFIRMATION GATE: submit form — Search flights? [auto-answering: yes]

  [06] click(x=688, y=101) -> clicked (688, 101)
  [07] scroll(dy=300) -> scrolled 300px
  [08] save_result(filename='flights_comparison.md', ...) -> saved flights_comparison.md (146 chars)
  [09] done(summary='Found the 3 cheapest flights and saved a comparison table.', success=True) -> ...

Goal:     find the 3 cheapest flights PHL to SFO next month and save a comparison table
Outcome:  SUCCESS (done)
Summary:  Found the 3 cheapest flights and saved a comparison table.
Steps:    10
Tokens:   10000 in / 500 out
Cost:     $0.0625
Run dir:  /tmp/browser_agent_demo_06h04e57/runs/demo
Artifacts: flights_comparison.md (in /tmp/browser_agent_demo_06h04e57/runs/demo/artifacts)

Cookie banner: auto-dismissed via 'reject' (reject preferred)
Confirmation gate fired for: ['Search flights']
```

## Step 3: Try a live run (optional, needs `ANTHROPIC_API_KEY`)

```bash
export ANTHROPIC_API_KEY=sk-ant-...

.venv/bin/python -m browser_agent run \
  "find the 3 cheapest flights PHL to SFO next month and save a comparison table" \
  --url "https://www.google.com/travel/flights"
```

Add `--headed` to watch Chromium live, or `--yes` to auto-approve form
submissions for unattended runs. To replay any completed run later without
calling Claude:

```bash
.venv/bin/python -m browser_agent replay runs/<run_name>
```

---

## What next

- Follow the full request/response pipeline in the [End-to-End Guide](end-to-end.md).
- Work through the hands-on [Tutorials](tutorials/index.md) (all runnable offline).
- Read [Concepts](concepts.md) for the screenshot loop, safety gates, and replay semantics.
