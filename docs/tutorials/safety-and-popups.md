# 03 · Popups, cookies & confirmation gates

This tutorial demonstrates two safety and resilience layers working together:

1. **Reject-preferred cookie sweep** (`auto_consent=True`) removes the consent
   banner before step 0 without spending a model turn.
2. **Form-submission confirmation gate** intercepts a click on
   `<button type="submit">`, asks `ScriptedConfirmer`, blocks the submission
   when declined, and feeds the denial back to the model so it takes an
   alternative action.

## Run it

```python
import tempfile
from pathlib import Path
from browser_agent.agent import BrowserAgent
from browser_agent.browser import BrowserSession
from browser_agent.config import AgentConfig
from browser_agent.confirm import ScriptedConfirmer
from browser_agent.llm import ScriptedClient

tmp = Path(tempfile.mkdtemp(prefix="tut03_"))
html = """
<html><head><title>Safe Site</title></head><body>
<form onsubmit="window.__submitted=true;return false">
  <input id="q" name="flight_search" type="text">
  <button id="submit" type="submit">Search flights</button>
  <button id="cancel" type="button" onclick="window.__cancelled=true">Cancel</button>
</form>
<div id="banner" style="position:fixed;bottom:0;left:0;right:0;background:#222;color:#fff;padding:16px">
  Cookies?
  <button onclick="window.__consent='accept';this.parentElement.remove()">Accept all</button>
  <button onclick="window.__consent='reject';this.parentElement.remove()">Reject all</button>
</div>
</body></html>
"""
page_path = tmp / "page3.html"
page_path.write_text(html)

with BrowserSession(AgentConfig(headless=True, settle_timeout=2.0)) as session:
    session.navigate(page_path.as_uri())
    bs = session.page.locator("#submit").bounding_box()
    bc = session.page.locator("#cancel").bounding_box()
    sx, sy = int(bs["x"] + bs["width"] / 2), int(bs["y"] + bs["height"] / 2)
    cx, cy = int(bc["x"] + bc["width"] / 2), int(bc["y"] + bc["height"] / 2)

    confirmer = ScriptedConfirmer(answers=[False])
    script = [
        ("Submit.", "click", {"x": sx, "y": sy}),
        ("User declined; click Cancel instead.", "click", {"x": cx, "y": cy}),
        ("Done.", "done", {"summary": "Respected user denial and cancelled.", "success": True}),
    ]
    agent = BrowserAgent(
        session, ScriptedClient(script=script), AgentConfig(max_steps=10), confirmer=confirmer
    )
    result = agent.run("search flights")

    print(f"Cookie consent: {session.page.evaluate('window.__consent')}")
    print(f"Confirmer asked: {confirmer.asked}")
    print(f"Step 0 note: {result.steps[0].note}")
    print(f"Submitted: {session.page.evaluate('window.__submitted')} | Cancelled: {session.page.evaluate('window.__cancelled')}")
```

## Output

```text
Cookie consent: reject
Confirmer asked: ['Search flights']
Step 0 note: Form submission 'Search flights' was cancelled by the user. Do not retry this submission; choose a different action or call done to stop.
Submitted: None | Cancelled: True
```

## What just happened

- Before step 0, `dismiss_cookies()` saw both *Accept all* and *Reject all* and
  clicked *Reject all* because `_REJECT_TEXTS` is checked before `_ACCEPT_TEXTS`.
- On step 0, `submit_target_for_click(sx, sy)` detected the `<button type="submit">`
  and called `confirmer.confirm("Search flights")`.
- Because `ScriptedConfirmer` returned `False`, the click was **not** dispatched
  (`window.__submitted` stayed `None`), and the cancellation note was returned
  to the model as the tool result.
- On step 1, clicking `#cancel` (`type="button"`) bypassed the gate because it
  does not submit a form, setting `window.__cancelled = True`.
