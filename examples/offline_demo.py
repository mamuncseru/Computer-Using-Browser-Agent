"""End-to-end offline demo — no API key required.

Builds a local "flight search" website and drives the full agent pipeline with a
*scripted* model standing in for the vision model. It exercises every headline
feature:

  * screenshot-based browser state and coordinate click/type/scroll actions
  * automatic cookie-banner dismissal (reject-preferred)
  * the human confirmation gate on the search form submission
  * a saved markdown comparison table (save_result artifact)
  * the replayable action log, replayed back without the model

Run it:  ``.venv/bin/python examples/offline_demo.py``
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from browser_agent.browser import BrowserSession
from browser_agent.config import AgentConfig
from browser_agent.llm import ScriptedClient
from browser_agent.replay import replay
from browser_agent.runner import format_step, format_summary, run_goal

# A small flight site: a search form up top, a bottom cookie banner, and a
# results table revealed on submit. Prices are known so the scripted model can
# build a truthful comparison table.
FLIGHTS = [("UA123", 198), ("AA456", 210), ("DL789", 175), ("B6111", 240), ("WN222", 189)]

SITE_HTML = """
<html><head><title>SkyFinder — Flights</title>
<style>body{font-family:sans-serif;margin:24px} input{margin:4px;padding:6px}
#banner{position:fixed;bottom:0;left:0;right:0;background:#222;color:#fff;padding:16px}
table{margin-top:16px;border-collapse:collapse} td,th{border:1px solid #ccc;padding:6px 12px}</style>
</head><body>
<h1>SkyFinder</h1>
<form id="search-form" onsubmit="showResults();return false">
  <input id="from" placeholder="From">
  <input id="to" placeholder="To">
  <input id="date" placeholder="YYYY-MM-DD">
  <button id="search" type="submit">Search flights</button>
</form>
<div id="results"></div>
<div id="banner">
  We value your privacy and use cookies.
  <button onclick="window.__consent='accept';this.parentElement.remove()">Accept all</button>
  <button onclick="window.__consent='reject';this.parentElement.remove()">Reject all</button>
</div>
<script>
  const flights = %s;
  function showResults() {
    window.__searched = true;
    const rows = flights.map(f => `<tr><td>${f[0]}</td><td>$${f[1]}</td></tr>`).join('');
    document.getElementById('results').innerHTML =
      '<h2>Results</h2><table><tr><th>Flight</th><th>Price</th></tr>' + rows + '</table>';
  }
</script>
</body></html>
""" % (str([[c, p] for c, p in FLIGHTS]))


class PrintingConfirmer:
    """Confirmer that prints the prompt and approves — stands in for a human 'y'."""

    def __init__(self):
        self.asked: list[str] = []

    def confirm(self, description: str) -> bool:
        self.asked.append(description)
        print(f"\n  >> CONFIRMATION GATE: submit form — {description}? [auto-answering: yes]\n")
        return True


def _center(session, selector):
    box = session.page.locator(selector).bounding_box()
    return int(box["x"] + box["width"] / 2), int(box["y"] + box["height"] / 2)


def build_script(session):
    """Predetermined actions using the live element coordinates."""
    fx, fy = _center(session, "#from")
    tx, ty = _center(session, "#to")
    dx, dy = _center(session, "#date")
    sx, sy = _center(session, "#search")
    cheapest = sorted(FLIGHTS, key=lambda f: f[1])[:3]
    table = "# Cheapest flights PHL → SFO (2026-08-15)\n\n| Rank | Flight | Price |\n|---|---|---|\n"
    table += "".join(f"| {i} | {c} | ${p} |\n" for i, (c, p) in enumerate(cheapest, 1))
    return [
        ("Type the origin airport.", "click", {"x": fx, "y": fy, "reason": "focus From"}),
        ("", "type_text", {"text": "PHL"}),
        ("Type the destination.", "click", {"x": tx, "y": ty, "reason": "focus To"}),
        ("", "type_text", {"text": "SFO"}),
        ("Type the date.", "click", {"x": dx, "y": dy, "reason": "focus date"}),
        ("", "type_text", {"text": "2026-08-15"}),
        ("Submit the search.", "click", {"x": sx, "y": sy, "reason": "search"}),
        ("Scroll to the results.", "scroll", {"dy": 300}),
        ("Save the comparison of the 3 cheapest flights.", "save_result",
         {"filename": "flights_comparison.md", "content": table}),
        ("The comparison table is saved.", "done",
         {"summary": "Found the 3 cheapest flights and saved a comparison table.", "success": True}),
    ]


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="browser_agent_demo_"))
    (tmp / "flights.html").write_text(SITE_HTML)
    url = (tmp / "flights.html").as_uri()
    config = AgentConfig(runs_dir=tmp / "runs", headless=True, settle_timeout=2.0)

    print("=" * 70)
    print("OFFLINE DEMO — scripted model, no API key required")
    print("=" * 70)
    print(f"Site:  {url}")

    session = BrowserSession(config).start()
    session.navigate(url)
    script = build_script(session)
    confirmer = PrintingConfirmer()

    print("\n-- Running the agent (screenshot -> action loop) --")
    result, run_dir = run_goal(
        "find the 3 cheapest flights PHL to SFO next month and save a comparison table",
        config=config, client=ScriptedClient(script=script), confirmer=confirmer,
        session=session, run_name="demo", on_step=lambda r: print(format_step(r)),
    )
    print(format_summary(result, run_dir, config.model))

    consent = session.page.evaluate("window.__consent")
    print(f"\nCookie banner: auto-dismissed via '{consent}' (reject preferred)")
    print(f"Confirmation gate fired for: {confirmer.asked}")

    artifact = (run_dir / "artifacts" / "flights_comparison.md").read_text()
    print("\n-- Saved artifact (flights_comparison.md) --")
    print(artifact)

    print("-- Replaying the recorded run WITHOUT the model --")
    rep = replay(run_dir, config, session=session)
    for s in rep.steps:
        print(f"  replay: {s.action} -> {s.note}")
    replayed_ok = session.page.evaluate("window.__searched") is True
    print(f"\nReplay reproduced the search submit in a fresh page state: {replayed_ok}")

    session.close()
    print("\nDemo complete. Full trace + screenshots in:", run_dir)
    return 0 if (result.success and replayed_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
