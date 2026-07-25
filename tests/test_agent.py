from browser_agent.agent import BrowserAgent
from browser_agent.config import AgentConfig
from browser_agent.llm import ScriptedClient, TokenUsage
from tests.conftest import center_of

SEARCH_PAGE = """
<html><head><title>Mini Search</title></head><body>
<input id="q" type="text" placeholder="search">
<button id="go" onclick="document.getElementById('res').textContent='results for '+document.getElementById('q').value">Go</button>
<div id="res">no results</div>
</body></html>
"""


def _agent(session, script, **cfg):
    client = ScriptedClient(script=script)
    agent = BrowserAgent(session, client, AgentConfig(max_steps=10, **cfg))
    return agent, client


def test_full_search_flow(session, make_page):
    url = make_page(SEARCH_PAGE)
    session.navigate(url)
    qx, qy = center_of(session.page, "#q")
    gx, gy = center_of(session.page, "#go")
    script = [
        ("I'll type the query.", "click", {"x": qx, "y": qy}),
        ("", "type_text", {"text": "flights"}),
        ("Now submit.", "click", {"x": gx, "y": gy}),
        ("Done.", "done", {"summary": "searched for flights", "success": True}),
    ]
    agent, _ = _agent(session, script)
    result = agent.run("search for flights")

    assert result.success is True
    assert session.page.locator("#res").text_content() == "results for flights"
    assert [s.action for s in result.steps] == ["click", "type_text", "click", "done"]
    assert result.stopped_reason == "done"


def test_cost_tracking_accumulates(session, make_page):
    session.navigate(make_page(SEARCH_PAGE))
    script = [("scroll a bit", "scroll", {"dy": 200}), ("done", "done", {"summary": "ok"})]
    client = ScriptedClient(script=script, per_turn_usage=TokenUsage(input=1000, output=100))
    agent = BrowserAgent(session, client, AgentConfig(model="claude-opus-4-8"))
    result = agent.run("scroll")

    assert result.usage.input == 2000
    assert result.usage.output == 200
    # 2000 in * $5/1M + 200 out * $25/1M = 0.01 + 0.005
    assert abs(result.cost_usd("claude-opus-4-8") - 0.015) < 1e-9


def test_save_result_stores_artifact(session, make_page):
    session.navigate(make_page(SEARCH_PAGE))
    script = [
        ("saving", "save_result", {"filename": "out.md", "content": "# table\n| a | b |"}),
        ("done", "done", {"summary": "saved", "success": True}),
    ]
    agent, _ = _agent(session, script)
    result = agent.run("save a table")
    assert result.artifacts["out.md"] == "# table\n| a | b |"


def test_screenshot_is_sent_to_model(session, make_page):
    session.navigate(make_page(SEARCH_PAGE))
    agent, client = _agent(session, [("done", "done", {"summary": "x"})])
    agent.run("look")
    first_message = client.seen_messages[0][0]
    kinds = [b["type"] for b in first_message["content"]]
    assert "image" in kinds and "text" in kinds


def test_max_steps_termination(session, make_page):
    session.navigate(make_page(SEARCH_PAGE))
    # Script never calls done; agent must stop at the cap.
    script = [("scroll", "scroll", {"dy": 50})] * 5
    client = ScriptedClient(script=script)
    agent = BrowserAgent(session, client, AgentConfig(max_steps=3))
    result = agent.run("loop forever")
    assert result.stopped_reason == "max_steps"
    assert len(result.steps) == 3


def test_tool_result_carries_next_screenshot(session, make_page):
    session.navigate(make_page(SEARCH_PAGE))
    agent, client = _agent(session, [("s", "scroll", {"dy": 100}), ("d", "done", {"summary": "x"})])
    agent.run("scroll then done")
    # Second model call should have received a tool_result with an image.
    second_call_messages = client.seen_messages[1]
    tool_result_msg = second_call_messages[-1]["content"][0]
    assert tool_result_msg["type"] == "tool_result"
    assert any(b["type"] == "image" for b in tool_result_msg["content"])
