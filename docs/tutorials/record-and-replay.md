# 04 · Record & replay runs offline

`run_goal()` attaches a `RunLogger` to `BrowserAgent.run()`, writing every
pre-step screenshot, `final.png`, `actions.jsonl`, `meta.json`, and any
`save_result` artifacts into a run directory. `replay()` then re-executes the
recorded browser actions in a fresh page state without contacting any model.

## Run it

```python
import tempfile
from pathlib import Path
from browser_agent.browser import BrowserSession
from browser_agent.config import AgentConfig
from browser_agent.confirm import AutoConfirmer
from browser_agent.llm import ScriptedClient
from browser_agent.replay import replay
from browser_agent.runlog import load_actions
from browser_agent.runner import run_goal

tmp = Path(tempfile.mkdtemp(prefix="tut04_"))
html = """
<html><head><title>Demo Page</title></head><body>
<input id="q" type="text" placeholder="Destination">
<button id="go" onclick="document.getElementById('out').textContent='Searching: '+document.getElementById('q').value">Go</button>
<div id="out">idle</div>
</body></html>
"""
page_path = tmp / "page1.html"
page_path.write_text(html)

cfg = AgentConfig(runs_dir=tmp / "runs", headless=True, settle_timeout=2.0)
with BrowserSession(cfg) as session:
    session.navigate(page_path.as_uri())
    box_q = session.page.locator("#q").bounding_box()
    box_go = session.page.locator("#go").bounding_box()
    qx, qy = int(box_q["x"] + box_q["width"] / 2), int(box_q["y"] + box_q["height"] / 2)
    gx, gy = int(box_go["x"] + box_go["width"] / 2), int(box_go["y"] + box_go["height"] / 2)

    script = [
        ("Focus.", "click", {"x": qx, "y": qy}),
        ("", "type_text", {"text": "NYC"}),
        ("Submit.", "click", {"x": gx, "y": gy}),
        ("Save.", "save_result", {"filename": "out.md", "content": "# NYC\n"}),
        ("Done.", "done", {"summary": "Searched NYC.", "success": True}),
    ]
    result, run_dir = run_goal(
        "search NYC",
        config=cfg,
        client=ScriptedClient(script=script),
        confirmer=AutoConfirmer(),
        session=session,
        run_name="tut04_run",
    )
    print("Files in run_dir:", sorted(p.name for p in run_dir.iterdir()))
    print("Recorded actions:", [r["action"] for r in load_actions(run_dir)])

    rep = replay(run_dir, cfg, session=session)
    print("Replayed actions:", [s.action for s in rep.steps])
    print("DOM after replay:", session.page.locator("#out").text_content())
```

## Output

```text
Files in run_dir: ['actions.jsonl', 'artifacts', 'final.png', 'meta.json', 'step_000.png', 'step_001.png', 'step_002.png', 'step_003.png', 'step_004.png']
Recorded actions: ['click', 'type_text', 'click', 'save_result', 'done']
Replayed actions: ['click', 'type_text', 'click']
DOM after replay: Searching: NYC
```

## Key details

- `run_dir` contains one screenshot per step (`step_000.png` … `step_004.png`)
  plus `final.png`, `actions.jsonl`, `meta.json`, and `artifacts/out.md`.
- `replay()` reads `start_url` from `meta.json`, navigates back to the starting
  page, and executes only the browser actions (`click`, `type_text`, `click`),
  skipping `save_result` and stopping at `done`.
- Internally, `replay()` passes `_NoModel()` as the model client — any attempt
  to contact a model raises `RuntimeError("replay must not call the model")`.
