from tests.conftest import center_of

CLICK_PAGE = """
<html><head><title>Click Page</title></head><body>
<button id="btn" onclick="document.getElementById('out').textContent='clicked'">
  Press me
</button>
<div id="out">untouched</div>
</body></html>
"""

FORM_PAGE = """
<html><head><title>Form Page</title></head><body>
<input id="box" type="text">
<div id="echo"></div>
<script>
  document.getElementById('box').addEventListener('keydown', (e) => {
    if (e.key === 'Enter')
      document.getElementById('echo').textContent = 'enter:' + e.target.value;
  });
</script>
</body></html>
"""

TALL_PAGE = """
<html><head><title>Tall Page</title></head>
<body style="height:5000px"><h1>top</h1></body></html>
"""


def test_state_returns_url_title_and_png(session, make_page):
    session.navigate(make_page(CLICK_PAGE))
    state = session.state()
    assert state.url.startswith("file://")
    assert state.title == "Click Page"
    assert state.screenshot[:8] == b"\x89PNG\r\n\x1a\n"


def test_click_at_coordinates(session, make_page):
    session.navigate(make_page(CLICK_PAGE))
    x, y = center_of(session.page, "#btn")
    session.click(x, y)
    assert session.page.locator("#out").text_content() == "clicked"


def test_type_into_focused_element_and_clear(session, make_page):
    session.navigate(make_page(FORM_PAGE))
    session.click(*center_of(session.page, "#box"))
    session.type_text("hello")
    assert session.page.locator("#box").input_value() == "hello"
    session.type_text("goodbye", clear=True)
    assert session.page.locator("#box").input_value() == "goodbye"


def test_press_key(session, make_page):
    session.navigate(make_page(FORM_PAGE))
    session.click(*center_of(session.page, "#box"))
    session.type_text("abc")
    session.press_key("Enter")
    assert session.page.locator("#echo").text_content() == "enter:abc"


def test_scroll_moves_viewport(session, make_page):
    session.navigate(make_page(TALL_PAGE))
    assert session.page.evaluate("window.scrollY") == 0
    session.scroll(600)
    assert session.page.evaluate("window.scrollY") > 0


def test_navigate_and_go_back(session, make_page):
    first = make_page(CLICK_PAGE, "first.html")
    second = make_page(TALL_PAGE, "second.html")
    session.navigate(first)
    session.navigate(second)
    assert session.page.url == second
    session.go_back()
    assert session.page.url == first
