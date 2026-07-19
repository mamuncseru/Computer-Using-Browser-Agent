"""Playwright wrapper: a real browser reduced to the actions a vision model needs.

The agent never sees the DOM — its whole world is ``PageState`` (url, title,
viewport screenshot). Actions are coordinate-based so the model's pixel
coordinates map 1:1 onto ``mouse.click(x, y)`` in a fixed-size viewport.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

from .config import AgentConfig


@dataclass
class PageState:
    url: str
    title: str
    screenshot: bytes  # PNG of the viewport (not full page)


class BrowserSession:
    """Synchronous Chromium session with coordinate-based actions.

    Every action method leaves the page settled; call :meth:`state` to get the
    screenshot the model should look at next.
    """

    def __init__(self, config: AgentConfig | None = None):
        self.config = config or AgentConfig()
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None

    # -- lifecycle -----------------------------------------------------------

    def start(self) -> "BrowserSession":
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=self.config.headless)
        self._context = self._browser.new_context(
            viewport={
                "width": self.config.viewport_width,
                "height": self.config.viewport_height,
            }
        )
        self._page = self._context.new_page()
        return self

    def close(self) -> None:
        if self._playwright is not None:
            self._playwright.stop()
        self._playwright = self._browser = self._context = self._page = None

    def __enter__(self) -> "BrowserSession":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.close()

    @property
    def page(self) -> Page:
        if self._page is None:
            raise RuntimeError("BrowserSession is not started")
        return self._page

    @property
    def context(self) -> BrowserContext:
        if self._context is None:
            raise RuntimeError("BrowserSession is not started")
        return self._context

    # -- actions -------------------------------------------------------------

    def navigate(self, url: str) -> None:
        self.page.goto(url, wait_until="load")
        self._settle()

    def go_back(self) -> None:
        self.page.go_back(wait_until="load")
        self._settle()

    def click(self, x: int, y: int) -> None:
        self.page.mouse.click(x, y)
        self._settle()

    def type_text(self, text: str, clear: bool = False) -> None:
        """Type into whatever element currently has focus."""
        if clear:
            self.page.keyboard.press("ControlOrMeta+a")
            self.page.keyboard.press("Delete")
        self.page.keyboard.type(text)
        self._settle()

    def press_key(self, key: str) -> None:
        """Press a named key, e.g. "Enter", "Tab", "Escape", "PageDown"."""
        self.page.keyboard.press(key)
        self._settle()

    def scroll(self, dy: int, x: int | None = None, y: int | None = None) -> None:
        """Wheel-scroll by ``dy`` pixels (positive = down) at (x, y).

        Defaults to the viewport centre so nested scrollable panes under the
        cursor scroll naturally.
        """
        x = self.config.viewport_width // 2 if x is None else x
        y = self.config.viewport_height // 2 if y is None else y
        self.page.mouse.move(x, y)
        self.page.mouse.wheel(0, dy)
        self._settle()

    def wait(self, seconds: float) -> None:
        time.sleep(min(seconds, 15.0))

    # -- state ---------------------------------------------------------------

    def state(self) -> PageState:
        return PageState(
            url=self.page.url,
            title=self.page.title(),
            screenshot=self.page.screenshot(type="png"),
        )

    def _settle(self) -> None:
        """Wait for any in-flight navigation, then a short paint delay."""
        try:
            self.page.wait_for_load_state(
                "load", timeout=self.config.settle_timeout * 1000
            )
        except Exception:
            pass  # no navigation happened, or the page is slow — screenshot anyway
        time.sleep(0.2)
