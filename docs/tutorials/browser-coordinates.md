# 01 · Drive Chromium by coordinates

This tutorial introduces `BrowserSession`, the synchronous Playwright wrapper
that exposes a real 1280×800 Chromium viewport through pixel-coordinate actions
and `PageState` screenshots.

## Run it

Save or pipe the following script to `.venv/bin/python` from the repository
root:

```python
import tempfile
from pathlib import Path
from browser_agent.browser import BrowserSession
from browser_agent.config import AgentConfig

tmp = Path(tempfile.mkdtemp(prefix="tut01_"))
html = """
<html><head><title>Demo Page</title></head><body>
<input id="q" type="text" placeholder="Destination">
<button id="go" onclick="document.getElementById('out').textContent='Searching: '+document.getElementById('q').value">Go</button>
<div id="out">idle</div>
</body></html>
"""
page_path = tmp / "page1.html"
page_path.write_text(html)
PNG_SIG = b"\x89PNG\r\n\x1a\n"

with BrowserSession(AgentConfig(headless=True, settle_timeout=2.0)) as session:
    session.navigate(page_path.as_uri())
    state = session.state()
    print(f"Title: {state.title}")
    print(f"PNG header valid: {state.screenshot[:8] == PNG_SIG} ({len(state.screenshot)} bytes)")

    # Locate pixel centers on the 1280x800 viewport (what a vision model estimates visually)
    box_q = session.page.locator("#q").bounding_box()
    box_go = session.page.locator("#go").bounding_box()
    qx, qy = int(box_q["x"] + box_q["width"] / 2), int(box_q["y"] + box_q["height"] / 2)
    gx, gy = int(box_go["x"] + box_go["width"] / 2), int(box_go["y"] + box_go["height"] / 2)

    session.click(qx, qy)
    session.type_text("SFO")
    session.click(gx, gy)
    print(f"Result text: {session.page.locator('#out').text_content()}")
```

## Output

```text
Title: Demo Page
PNG header valid: True (6991 bytes)
Result text: Searching: SFO
```

## What just happened

1. `BrowserSession` launched headless Chromium with a `1280×800` viewport
   (defaults from `AgentConfig`).
2. `session.state()` returned a `PageState(url, title, screenshot)` containing
   the viewport PNG bytes — the exact observation later sent to the vision
   model.
3. `session.click(qx, qy)`, `session.type_text("SFO")`, and `session.click(gx, gy)`
   drove the page purely through mouse and keyboard coordinates, calling
   `_settle()` after each action to wait for `load` and pump Playwright's event
   loop.
