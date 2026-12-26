# 02 · Build a scripted agent loop

`BrowserAgent` talks to any object implementing the `ModelClient` protocol.
In live runs that is `AnthropicClient`; in tests and tutorials it is
`ScriptedClient`, which yields predetermined `(text, action_name, action_input)`
turns and records token usage on every step.

## Run it

```python
import tempfile
from pathlib import Path
from browser_agent.agent import BrowserAgent
from browser_agent.browser import BrowserSession
from browser_agent.config import AgentConfig
from browser_agent.llm import ScriptedClient, TokenUsage
from browser_agent.runner import format_step

tmp = Path(tempfile.mkdtemp(prefix="tut02_"))
html = """
<html><head><title>Demo Page</title></head><body>
<input id="q" type="text" placeholder="Destination">
<button id="go" onclick="document.getElementById('out').textContent='Searching: '+document.getElementById('q').value">Go</button>
<div id="out">idle</div>
</body></html>
"""
page_path = tmp / "page1.html"
page_path.write_text(html)

with BrowserSession(AgentConfig(headless=True, settle_timeout=2.0)) as session:
    session.navigate(page_path.as_uri())
    box_q = session.page.locator("#q").bounding_box()
    box_go = session.page.locator("#go").bounding_box()
    qx, qy = int(box_q["x"] + box_q["width"] / 2), int(box_q["y"] + box_q["height"] / 2)
    gx, gy = int(box_go["x"] + box_go["width"] / 2), int(box_go["y"] + box_go["height"] / 2)

    script = [
        ("Focus input.", "click", {"x": qx, "y": qy, "reason": "focus query"}),
        ("", "type_text", {"text": "PHL to SFO"}),
        ("Click Go.", "click", {"x": gx, "y": gy, "reason": "run search"}),
        ("Save summary.", "save_result", {"filename": "note.md", "content": "# Search\nQuery: PHL to SFO\n"}),
        ("Finished.", "done", {"summary": "Searched for PHL to SFO and saved note.md.", "success": True}),
    ]
    client = ScriptedClient(script=script, per_turn_usage=TokenUsage(input=1000, output=100))
    agent = BrowserAgent(session, client, AgentConfig(model="claude-opus-4-8", max_steps=10))
    result = agent.run("search PHL to SFO and save a note")

    for s in result.steps:
        print(format_step(s))
    print(f"Success: {result.success} | Stopped: {result.stopped_reason}")
    print(f"Usage: {result.usage.input} in / {result.usage.output} out | Cost: ${result.cost_usd('claude-opus-4-8'):.4f}")
    print(f"Artifacts: {list(result.artifacts.keys())}")
```

## Output

```text
  [00] click(x=100, y=18) -> clicked (100, 18)
  [01] type_text(text='PHL to SFO') -> typed 10 chars
  [02] click(x=213, y=18) -> clicked (213, 18)
  [03] save_result(filename='note.md', content='# Search\nQuery: PHL to SFO\n') -> saved note.md (27 chars)
  [04] done(summary='Searched for PHL to SFO and saved note.md.', success=True) -> Searched for PHL to SFO and saved note.md.
Success: True | Stopped: done
Usage: 5000 in / 500 out | Cost: $0.0375
Artifacts: ['note.md']
```

## How cost is computed

`ScriptedClient` reported `1000` input tokens and `100` output tokens on each of
the 5 turns (`5000` in, `500` out). Using `PRICING["claude-opus-4-8"]` in
`browser_agent/llm.py` (\$5 / 1M input, \$25 / 1M output):

$$
\frac{5000 \times 5 + 500 \times 25}{1{,}000{,}000} = \$0.0375
$$

If the script never calls `done`, the loop stops automatically at
`config.max_steps` with `result.stopped_reason == "max_steps"`.
