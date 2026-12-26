# CLI & Live Runs

The package exposes a two-subcommand CLI through `python -m browser_agent`
(`browser_agent/__main__.py`): `run` and `replay`.

---

## `run` — execute a natural-language goal

```bash
export ANTHROPIC_API_KEY=...

.venv/bin/python -m browser_agent run \
  "find the 3 cheapest flights PHL to SFO next month and save a comparison table" \
  --url "https://www.google.com/travel/flights"
```

If `ANTHROPIC_API_KEY` is not set, `run` prints an error to stderr pointing to
`examples/offline_demo.py` and exits with code `2`.

### Flags

| Flag | Default | Meaning |
| --- | --- | --- |
| `goal` (positional) | required | Natural-language goal string sent to the vision model |
| `--url` | `None` | Starting URL to navigate to before step 0 |
| `--model` | `claude-opus-4-8` | Anthropic model identifier passed to `AnthropicClient` |
| `--max-steps` | `40` | Maximum agent turns before stopping with `stopped_reason="max_steps"` |
| `--name` | `run_YYYYMMDD_HHMMSS` | Directory name created under `--runs-dir` |
| `--runs-dir` | `runs` | Parent directory where run folders are stored |
| `--yes` | `False` | Bypass the form-submission confirmation gate (`AutoConfirmer`) |
| `--headless` / `--headed` | `--headless` | Run Chromium headless (default) or open a visible browser window |

### Exit codes

- `0`: `result.success` is `True`.
- `1`: `result.success` is `False` (e.g., `done(success=False)` or `max_steps` reached).
- `2`: `ANTHROPIC_API_KEY` is missing.

### Common invocations

```bash
# Watch the browser window live
.venv/bin/python -m browser_agent run "check weather in Boston" --url "https://weather.gov" --headed

# Unattended run with auto-confirmed form submissions and a custom run name
.venv/bin/python -m browser_agent run "search flights" --url "https://example.com" --yes --name flight_check

# Use Sonnet with a tighter step cap
.venv/bin/python -m browser_agent run "…" --url "…" --model claude-sonnet-5 --max-steps 15
```

---

## `replay` — re-execute a recorded run without the model

```bash
.venv/bin/python -m browser_agent replay runs/run_20260724_101500
```

Add `--headed` to watch the replayed actions execute in a visible Chromium
window:

```bash
.venv/bin/python -m browser_agent replay runs/run_20260724_101500 --headed
```

`replay` requires no `ANTHROPIC_API_KEY`. It reads `start_url` from
`<run_dir>/meta.json` and the action list from `<run_dir>/actions.jsonl`.

---

## Run directory layout

Every `run` writes a self-contained directory:

```text
runs/<name>/
  meta.json          goal, model, start_url, success, summary, stopped_reason,
                     steps, usage, cost_usd, artifacts, started_at, finished_at
  actions.jsonl      one JSON object per executed step (the replay program)
  step_000.png …     viewport screenshot captured before each step
  final.png          viewport screenshot captured after the run ended
  artifacts/…        files saved by the model via save_result
```
