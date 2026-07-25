from browser_agent.agent import BrowserAgent
from browser_agent.config import AgentConfig
from browser_agent.confirm import ScriptedConfirmer
from browser_agent.llm import ScriptedClient
from tests.conftest import center_of

FORM_PAGE = """
<html><head><title>Submit Site</title></head><body>
<form onsubmit="window.__submitted=true;return false">
  <input id="q" name="q" type="text">
  <button id="go" type="submit">Search flights</button>
  <button id="help" type="button" onclick="window.__help=true">Help</button>
</form>
</body></html>
"""


def _run(session, make_page, script, answers, **cfg):
    session.navigate(make_page(FORM_PAGE))
    confirmer = ScriptedConfirmer(answers=list(answers))
    agent = BrowserAgent(
        session, ScriptedClient(script=script), AgentConfig(max_steps=10, **cfg),
        confirmer=confirmer,
    )
    result = agent.run("use the form")
    return result, confirmer


def test_submit_click_asks_and_proceeds_on_yes(session, make_page):
    session.navigate(make_page(FORM_PAGE))
    gx, gy = center_of(session.page, "#go")
    result, confirmer = _run(
        session, make_page,
        script=[("submit", "click", {"x": gx, "y": gy}), ("done", "done", {"summary": "ok"})],
        answers=[True],
    )
    assert len(confirmer.asked) == 1
    assert "Search flights" in confirmer.asked[0]
    assert session.page.evaluate("window.__submitted") is True


def test_submit_click_blocked_on_no_and_reported(session, make_page):
    session.navigate(make_page(FORM_PAGE))
    gx, gy = center_of(session.page, "#go")
    hx, hy = center_of(session.page, "#help")
    result, confirmer = _run(
        session, make_page,
        script=[
            ("submit", "click", {"x": gx, "y": gy}),   # denied
            ("fallback", "click", {"x": hx, "y": hy}),  # model re-plans
            ("done", "done", {"summary": "stopped"}),
        ],
        answers=[False],
    )
    assert session.page.evaluate("window.__submitted") is None  # not submitted
    assert session.page.evaluate("window.__help") is True       # re-planned action ran
    # The denial note is recorded on the step and thus fed back to the model.
    assert "cancelled by the user" in result.steps[0].note


def test_enter_in_form_field_triggers_gate(session, make_page):
    session.navigate(make_page(FORM_PAGE))
    qx, qy = center_of(session.page, "#q")
    result, confirmer = _run(
        session, make_page,
        script=[
            ("focus", "click", {"x": qx, "y": qy}),
            ("type", "type_text", {"text": "PHL"}),
            ("submit", "press_key", {"key": "Enter"}),
            ("done", "done", {"summary": "ok"}),
        ],
        answers=[True],
    )
    assert any("Enter in form" in a for a in confirmer.asked)
    assert session.page.evaluate("window.__submitted") is True


def test_plain_button_click_does_not_ask(session, make_page):
    session.navigate(make_page(FORM_PAGE))
    hx, hy = center_of(session.page, "#help")
    result, confirmer = _run(
        session, make_page,
        script=[("help", "click", {"x": hx, "y": hy}), ("done", "done", {"summary": "ok"})],
        answers=[],
    )
    assert confirmer.asked == []  # non-submit click never gated
    assert session.page.evaluate("window.__help") is True


def test_auto_confirm_bypasses_gate(session, make_page):
    session.navigate(make_page(FORM_PAGE))
    gx, gy = center_of(session.page, "#go")
    result, confirmer = _run(
        session, make_page,
        script=[("submit", "click", {"x": gx, "y": gy}), ("done", "done", {"summary": "ok"})],
        answers=[],
        auto_confirm=True,
    )
    assert confirmer.asked == []
    assert session.page.evaluate("window.__submitted") is True
