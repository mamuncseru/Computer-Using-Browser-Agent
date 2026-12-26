# Roadmap

All eight phases of the project (Phases 0 through 7) are complete. Each phase
was implemented and committed incrementally, with offline Playwright tests added
at every step. The original build checklist is preserved in
[`ROADMAP.md`](https://github.com/mamuncseru/Computer-Using-Browser-Agent/blob/main/ROADMAP.md).

## Phase status

| Phase | Milestone | Deliverable | Status |
| --- | --- | --- | --- |
| **Phase 0** | Scaffold | Git repo, `.venv` (Python 3.11), `requirements.txt`, user-level Chromium install, package skeleton, `AgentConfig` | ✅ Done |
| **Phase 1** | Browser controller | `BrowserSession` wrapping sync Playwright: `navigate`, `go_back`, `click(x, y)`, `type_text`, `press_key`, `scroll`, `wait`, `PageState` on fixed 1280×800 viewport | ✅ Done |
| **Phase 2** | Vision agent loop | `ModelClient` (`AnthropicClient` + `ScriptedClient`), 10-action tool schema, single-tool-per-turn loop, per-turn token and USD cost tracking, `max_steps` cap | ✅ Done |
| **Phase 3** | Popup & cookie-banner handling | Auto-handled JS dialogs (`alert`/`confirm`/`prompt`), newest-tab following + `close_tab`, reject-preferred heuristic cookie sweep after navigations | ✅ Done |
| **Phase 4** | Submission confirmation gate | `elementFromPoint` and `activeElement` form-submit detection, `Confirmer` protocol (`ConsoleConfirmer`, `AutoConfirmer`, `ScriptedConfirmer`), denial feedback to model, `--yes` flag | ✅ Done |
| **Phase 5** | Replayable action log | `RunLogger` writing `step_NNN.png`, `final.png`, `actions.jsonl`, `meta.json`, and `artifacts/`; model-free `replay()` guarded by `_NoModel` | ✅ Done |
| **Phase 6** | Goal runner + CLI | `run_goal()` orchestration, `save_result` artifact tool, live step trace and summary formatting, `python -m browser_agent {run,replay}` CLI | ✅ Done |
| **Phase 7** | Offline demo + docs | `examples/offline_demo.py` (local `SkyFinder` flight site + scripted model exercising the full pipeline), subprocess demo test, documentation | ✅ Done |

## Environment notes

- **Offline-first testing**: all 30 tests and `examples/offline_demo.py` run
  locally without `ANTHROPIC_API_KEY`.
- **Live runs**: require `ANTHROPIC_API_KEY` in the environment and default to
  `claude-opus-4-8` (override with `--model`).
- **Chromium**: installed via `playwright install chromium` at user level, with
  no root privileges required.
