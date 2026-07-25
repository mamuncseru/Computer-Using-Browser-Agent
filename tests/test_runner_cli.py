import json

from browser_agent.__main__ import build_parser, main
from browser_agent.config import AgentConfig
from browser_agent.llm import ScriptedClient
from browser_agent.runner import format_step, format_summary, run_goal
from tests.conftest import center_of

PAGE = """
<html><head><title>Runner Site</title></head><body>
<input id="q" type="text">
<button id="go" onclick="document.getElementById('o').textContent='ok'">Go</button>
<div id="o">idle</div>
</body></html>
"""


def test_run_goal_end_to_end_offline(session, make_page, tmp_path):
    url = make_page(PAGE)
    session.navigate(url)
    qx, qy = center_of(session.page, "#q")
    script = [
        ("type", "click", {"x": qx, "y": qy}),
        ("", "type_text", {"text": "hello"}),
        ("save", "save_result", {"filename": "out.md", "content": "# done"}),
        ("done", "done", {"summary": "completed", "success": True}),
    ]
    config = AgentConfig(runs_dir=tmp_path / "runs")
    result, run_dir = run_goal(
        "do the thing", start_url=url, config=config,
        client=ScriptedClient(script=script), session=session, run_name="r1",
    )
    assert result.success is True
    assert run_dir == tmp_path / "runs" / "r1"
    assert (run_dir / "meta.json").exists()
    assert (run_dir / "artifacts" / "out.md").read_text() == "# done"
    meta = json.loads((run_dir / "meta.json").read_text())
    assert meta["goal"] == "do the thing"


def test_format_helpers(session, make_page, tmp_path):
    url = make_page(PAGE)
    session.navigate(url)
    result, run_dir = run_goal(
        "look", start_url=url, config=AgentConfig(runs_dir=tmp_path / "runs"),
        client=ScriptedClient(script=[("done", "done", {"summary": "ok", "success": True})]),
        session=session, run_name="r2",
    )
    summary = format_summary(result, run_dir, "claude-opus-4-8")
    assert "SUCCESS" in summary
    assert "Cost:" in summary
    assert str(run_dir) in summary


def test_cli_run_requires_api_key(monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    code = main(["run", "some goal"])
    assert code == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_cli_parser_accepts_run_and_replay():
    parser = build_parser()
    args = parser.parse_args(["run", "my goal", "--url", "https://x", "--yes", "--max-steps", "7"])
    assert args.command == "run" and args.yes is True and args.max_steps == 7
    args = parser.parse_args(["replay", "runs/foo", "--headed"])
    assert args.command == "replay" and args.headless is False
