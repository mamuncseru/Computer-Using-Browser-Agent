# Tutorials

These four tutorials walk through the `browser_agent` package from the lowest
layer (`BrowserSession`) up to full recorded runs and model-free replay. Every
code snippet runs locally on headless Chromium with `.venv/bin/python` and
requires **no API key**.

| # | Tutorial | What you build |
| --- | --- | --- |
| 01 | [Drive Chromium by coordinates](browser-coordinates.md) | Launch `BrowserSession`, capture `PageState` PNGs, and drive clicks and typing by pixel coordinates |
| 02 | [Build a scripted agent loop](scripted-agent.md) | Wire `ScriptedClient` into `BrowserAgent`, save a markdown artifact, and inspect token usage and USD cost |
| 03 | [Popups, cookies & confirmation gates](safety-and-popups.md) | Watch reject-preferred cookie dismissal and see how a denied form submission feeds back into the model |
| 04 | [Record & replay runs offline](record-and-replay.md) | Log screenshots, `actions.jsonl`, and `meta.json` with `run_goal()`, then re-execute the run via `replay()` with zero LLM calls |
