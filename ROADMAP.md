# Roadmap — computer_using_or_browser_agent (#4 in my_ten_agentic_ai)

A browser agent that drives a real Chromium browser through Playwright and decides
what to do next by feeding **screenshots** to a vision model (Claude). It takes
natural-language goals like *"find the 3 cheapest flights PHL → SFO next month and
save a comparison table"* and works the page the way a person would: look, click,
type, scroll.

Core requirements:

- **Screenshot-based state** — the model sees pixels, not the DOM.
- **click / type / scroll actions** — coordinate-based, computer-use style.
- **Popup + cookie-banner handling** — auto-dismissed heuristically, model handles the rest visually.
- **Confirmation prompt before any form submission** — a human gate on the risky action class.
- **Replayable action log** — every step recorded; a run can be re-executed without the model.

One commit per phase; each phase is checked off in the commit that completes it.

## Phases

- [x] **Phase 0 — Scaffold**: git repo, `.venv` (python3.11), deps (playwright, anthropic,
  pydantic, pytest), Chromium install + headless smoke test on this machine, package
  skeleton, config, this roadmap.
- [x] **Phase 1 — Browser controller**: `BrowserSession` wrapping sync Playwright —
  launch/goto/screenshot, `click(x, y)`, `type_text`, `press_key`, `scroll`, back,
  `PageState` (url, title, PNG bytes) after every action. Fixed 1280×800 viewport so
  model coordinates map 1:1 to pixels. Offline tests against local HTML pages.
- [x] **Phase 2 — Vision agent loop**: Anthropic tool-use loop — each turn the model
  receives the current screenshot + url/title and answers with exactly one action tool
  call (`click`, `type_text`, `press_key`, `scroll`, `navigate`, `go_back`, `wait`,
  `done`). Per-turn token/cost tracking, step cap. Tests with a scripted fake client.
- [x] **Phase 3 — Popup & cookie-banner handling**: auto-dismiss JS dialogs, popup/new-tab
  policy (agent follows the newest tab, `close_tab` tool to back out), heuristic
  cookie-consent sweep (known containers + button-text matching, prefer reject) run
  after navigations; everything logged. Model prompt covers what heuristics miss.
- [x] **Phase 4 — Submission confirmation gate**: before executing a click or Enter that
  would submit a form (detected via `elementFromPoint` / focused-element inspection),
  ask the human for y/n confirmation. Denials are reported back to the model so it can
  re-plan. `--yes` flag for unattended runs; injectable confirmer for tests.
- [x] **Phase 5 — Replayable action log**: per-run directory with `actions.jsonl`
  (step, timestamp, action, params, url before/after, outcome) + numbered screenshots
  + `meta.json`. `replay` command re-executes a recorded run in the browser without
  calling the model.
- [x] **Phase 6 — Goal runner + CLI**: `run` command that takes a goal string, gives the
  model a `save_result` tool for artifacts (e.g. the markdown comparison table), writes
  artifacts into the run directory, prints a summary. `python -m browser_agent run|replay`.
- [x] **Phase 7 — Offline demo + docs**: end-to-end offline demo (local HTML "flight site"
  + scripted model) proving the whole pipeline without an API key, README walkthrough,
  final test pass.

## Environment notes

- No `ANTHROPIC_API_KEY` on this machine — live runs need a key; all tests and the
  demo run offline with a scripted fake model client.
- Chromium comes from `playwright install chromium` (user-level, no root needed).
