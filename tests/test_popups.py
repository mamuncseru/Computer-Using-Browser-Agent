from browser_agent.agent import BrowserAgent
from browser_agent.config import AgentConfig
from browser_agent.llm import ScriptedClient
from tests.conftest import center_of

COOKIE_PAGE = """
<html><head><title>Cookie Site</title></head><body>
<div id="content">real content</div>
<div id="banner" style="position:fixed;bottom:0;left:0;right:0;background:#eee;padding:20px">
  We use cookies.
  <button onclick="window.__consent='accept';document.getElementById('banner').remove()">Accept all</button>
  <button onclick="window.__consent='reject';document.getElementById('banner').remove()">Reject all</button>
</div>
</body></html>
"""

DIALOG_PAGE = """
<html><head><title>Dialog Site</title></head><body>
<button id="boom" onclick="alert('surprise');window.__afterAlert=true">Trigger</button>
</body></html>
"""

POPUP_TARGET = "<html><head><title>Popup Tab</title></head><body><h1>popup</h1></body></html>"

OPENER_TEMPLATE = """
<html><head><title>Opener</title></head><body>
<a id="open" href="{href}" target="_blank">open tab</a>
</body></html>
"""


def test_cookie_banner_rejected_by_default(session, make_page):
    session.navigate(make_page(COOKIE_PAGE))
    clicked = session.dismiss_cookies()
    assert clicked == ["reject all"]  # reject preferred over accept
    assert session.page.evaluate("window.__consent") == "reject"


def test_consent_swept_at_run_start(session, make_page):
    session.navigate(make_page(COOKIE_PAGE))
    agent = BrowserAgent(
        session, ScriptedClient(script=[("done", "done", {"summary": "x"})]),
        AgentConfig(auto_consent=True),
    )
    agent.run("just look")
    assert session.page.evaluate("window.__consent") == "reject"


def test_auto_consent_disabled_leaves_banner(session, make_page):
    session.navigate(make_page(COOKIE_PAGE))
    agent = BrowserAgent(
        session, ScriptedClient(script=[("done", "done", {"summary": "x"})]),
        AgentConfig(auto_consent=False),
    )
    agent.run("just look")
    assert session.page.evaluate("window.__consent") is None


def test_js_dialog_auto_dismissed_without_hanging(session, make_page):
    session.navigate(make_page(DIALOG_PAGE))
    x, y = center_of(session.page, "#boom")
    session.click(x, y)  # would block forever if the alert weren't handled
    assert session.page.evaluate("window.__afterAlert") is True
    assert session.dismissed_dialogs[-1]["type"] == "alert"
    assert session.dismissed_dialogs[-1]["message"] == "surprise"


def test_popup_is_followed_and_closable(session, make_page):
    popup_url = make_page(POPUP_TARGET, "popup.html")
    opener_url = make_page(OPENER_TEMPLATE.format(href=popup_url), "opener.html")
    session.navigate(opener_url)
    x, y = center_of(session.page, "#open")
    session.click(x, y)
    assert session.popups_opened == 1
    assert session.page.title() == "Popup Tab"  # active page follows newest tab
    # close_tab backs out to the opener
    agent = BrowserAgent(session, ScriptedClient(script=[]), AgentConfig())
    agent._close_tab()
    assert session.page.title() == "Opener"
