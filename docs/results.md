# Results & Verification

This repository is an engineering build of a screenshot-driven browser agent
rather than a benchmark paper, so verification consists of two reproducible,
offline artifacts: the **30-test Playwright suite** and the **end-to-end offline
flight-search demo** (`examples/offline_demo.py`). No live-web benchmark numbers
are claimed because live runs require an external `ANTHROPIC_API_KEY` and
depend on third-party sites that change over time.

---

## Test suite summary

Running `.venv/bin/pytest -q` executes **30 tests** against a real headless
Chromium instance in ~35 seconds:

| Test file | Tests | What is verified |
| --- | ---: | --- |
| `tests/test_browser.py` | 6 | `PageState` PNG/URL/title, coordinate `click`, `type_text` + `clear=True`, `press_key`, `scroll`, `navigate` + `go_back` |
| `tests/test_agent.py` | 6 | Full multi-step search flow, cumulative token & USD cost tracking (`claude-opus-4-8`), `save_result` artifacts, initial screenshot delivery, `max_steps` cap, `tool_result` next-screenshot delivery |
| `tests/test_popups.py` | 5 | Reject-preferred cookie banner dismissal, consent sweep at run start, `auto_consent=False` opt-out, JS `alert` auto-dismissal without hanging, popup tab following + `close_tab` return |
| `tests/test_confirm.py` | 5 | Submit button click prompt + approve, submit click denial + feedback to model + re-plan, `Enter` in form input triggers gate, non-submit button bypasses gate, `auto_confirm=True` bypasses gate |
| `tests/test_runlog_replay.py` | 3 | Run directory structure (`actions.jsonl`, `step_000.png`, `final.png`, `meta.json`, `artifacts/`), model-free `replay()` reproduces DOM state, `replay()` skips `done` and `save_result` |
| `tests/test_runner_cli.py` | 4 | `run_goal()` end-to-end offline, `format_summary()` output, CLI `run` exit code 2 when `ANTHROPIC_API_KEY` is unset, CLI argument parser for `run` and `replay` |
| `tests/test_demo.py` | 1 | Subprocess execution of `examples/offline_demo.py` verifying outcome, cookie rejection, confirmation gate, cheapest flight (`DL789`), and replay reproduction |
| **Total** | **30** | **30 / 30 passed** |

---

## Offline flight-search demo trace

Running `.venv/bin/python examples/offline_demo.py` serves a local HTML flight
search site (`SkyFinder`) with five flights (`UA123` \$198, `AA456` \$210,
`DL789` \$175, `B6111` \$240, `WN222` \$189) and a bottom cookie banner offering
both *Accept all* and *Reject all*.

### Step-by-step execution

```text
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
```

### Summary metrics

| Metric | Observed value |
| --- | --- |
| Goal | `find the 3 cheapest flights PHL to SFO next month and save a comparison table` |
| Outcome | `SUCCESS (done)` |
| Steps executed | `10` (8 browser actions + `save_result` + `done`) |
| Scripted token usage | `10000 in / 500 out` (default `ScriptedClient`: 1000 in / 50 out per turn) |
| Computed cost (`claude-opus-4-8`) | `$0.0625` (`10000 * 5/1M + 500 * 25/1M`) |
| Cookie banner outcome | Auto-dismissed via `'reject'` (reject preferred over accept) |
| Confirmation gate | Fired once for `['Search flights']` |
| Saved artifact | `artifacts/flights_comparison.md` (146 chars) |
| Model-free replay | Replayed 8 browser actions; `window.__searched === true` in fresh page state |

### Saved comparison table (`flights_comparison.md`)

| Rank | Flight | Price |
| --- | --- | --- |
| 1 | DL789 | \$175 |
| 2 | WN222 | \$189 |
| 3 | UA123 | \$198 |

### Model-free replay output

```text
-- Replaying the recorded run WITHOUT the model --
  replay: click -> clicked (124, 101)
  replay: type_text -> typed 3 chars
  replay: click -> clicked (329, 101)
  replay: type_text -> typed 3 chars
  replay: click -> clicked (535, 101)
  replay: type_text -> typed 10 chars
  replay: click -> clicked (688, 101)
  replay: scroll -> scrolled 300px

Replay reproduced the search submit in a fresh page state: True
```
