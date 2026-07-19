import pytest

from browser_agent.browser import BrowserSession
from browser_agent.config import AgentConfig


@pytest.fixture(scope="session")
def session():
    """One shared headless Chromium session for the whole test run."""
    s = BrowserSession(AgentConfig(settle_timeout=2.0)).start()
    yield s
    s.close()


@pytest.fixture
def make_page(tmp_path):
    """Write an HTML file and return its file:// URL."""

    def _make(html: str, name: str = "page.html") -> str:
        path = tmp_path / name
        path.write_text(html)
        return path.as_uri()

    return _make


def center_of(page, selector: str) -> tuple[int, int]:
    """Viewport coordinates of an element's centre — what the model would 'see'."""
    box = page.locator(selector).bounding_box()
    assert box is not None, f"no bounding box for {selector}"
    return int(box["x"] + box["width"] / 2), int(box["y"] + box["height"] / 2)
