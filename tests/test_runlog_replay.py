import json

from browser_agent.agent import BrowserAgent
from browser_agent.config import AgentConfig
from browser_agent.confirm import AutoConfirmer
from browser_agent.llm import ScriptedClient
from browser_agent.replay import replay
from browser_agent.runlog import RunLogger, load_actions, new_run_dir
from tests.conftest import center_of

SEARCH_PAGE = """
<html><head><title>Replay Site</title></head><body>
<input id="q" type="text">
<button id="go" onclick="document.getElementById('out').textContent='searched:'+document.getElementById('q').value">Go</button>
<div id="out">idle</div>
</body></html>
"""


def _record_run(session, make_page, tmp_path):
    url = make_page(SEARCH_PAGE)
    session.navigate(url)
    qx, qy = center_of(session.page, "#q")
    gx, gy = center_of(session.page, "#go")
    script = [
        ("type query", "click", {"x": qx, "y": qy}),
        ("", "type_text", {"text": "PHL"}),
        ("submit", "click", {"x": gx, "y": gy}),
        ("save", "save_result", {"filename": "res.md", "content": "# result\nPHL"}),
        ("done", "done", {"summary": "searched", "success": True}),
    ]
    run_dir = new_run_dir(tmp_path / "runs", "run_test")
    agent = BrowserAgent(session, ScriptedClient(script=script), AgentConfig(),
                         confirmer=AutoConfirmer())
    result = agent.run("search PHL", logger=RunLogger(run_dir))
    return run_dir, result


def test_run_directory_contents(session, make_page, tmp_path):
    run_dir, result = _record_run(session, make_page, tmp_path)

    rows = load_actions(run_dir)
    assert [r["action"] for r in rows] == ["click", "type_text", "click", "save_result", "done"]
    assert all("timestamp" in r for r in rows)

    # One screenshot per step, plus a final one.
    assert (run_dir / "step_000.png").exists()
    assert (run_dir / "final.png").exists()

    meta = json.loads((run_dir / "meta.json").read_text())
    assert meta["goal"] == "search PHL"
    assert meta["success"] is True
    assert meta["artifacts"] == ["res.md"]
    assert meta["start_url"].startswith("file://")

    assert (run_dir / "artifacts" / "res.md").read_text() == "# result\nPHL"


def test_replay_reproduces_run_without_model(session, make_page, tmp_path):
    run_dir, _ = _record_run(session, make_page, tmp_path)

    # Replay in a brand-new browser session — no model client involved.
    rep = replay(run_dir, AgentConfig(settle_timeout=2.0), session=session)
    assert [s.action for s in rep.steps] == ["click", "type_text", "click"]
    assert rep.steps[-1].url_after.startswith("file://")

    # Re-apply the recorded actions in the shared session and confirm the
    # recorded coordinates reproduce the original search effect in the DOM.
    from browser_agent.agent import BrowserAgent
    from browser_agent.confirm import AutoConfirmer
    from browser_agent.llm import ScriptedClient

    session.navigate(json.loads((run_dir / "meta.json").read_text())["start_url"])
    agent = BrowserAgent(session, ScriptedClient(script=[]), AgentConfig(),
                         confirmer=AutoConfirmer())
    for row in load_actions(run_dir):
        if row["action"] in ("done", "save_result"):
            continue
        agent._execute_browser_action(row["action"], row["params"])
    assert session.page.locator("#out").text_content() == "searched:PHL"


def test_replay_skips_done_and_save(session, make_page, tmp_path):
    run_dir, _ = _record_run(session, make_page, tmp_path)
    rep = replay(run_dir, AgentConfig(settle_timeout=2.0), session=session)
    assert "done" not in [s.action for s in rep.steps]
    assert "save_result" not in [s.action for s in rep.steps]
