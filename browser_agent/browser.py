"""Playwright wrapper: a real browser reduced to the actions a vision model needs.

The agent never sees the DOM — its whole world is ``PageState`` (url, title,
viewport screenshot). Actions are coordinate-based so the model's pixel
coordinates map 1:1 onto ``mouse.click(x, y)`` in a fixed-size viewport.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from playwright.sync_api import Browser, BrowserContext, Dialog, Page, Playwright, sync_playwright

from .config import AgentConfig

# Consent-button text, lowercased. Reject wins over accept when both are present
# so the agent declines tracking by default.
_REJECT_TEXTS = ("reject all", "reject", "decline", "necessary only", "only necessary", "no thanks")
_ACCEPT_TEXTS = ("accept all", "accept", "i agree", "agree", "allow all", "got it", "ok")

# JS that finds a visible consent button and returns its centre, or null.
_FIND_CONSENT_JS = """
([rejectTexts, acceptTexts]) => {
  const sel = 'button, [role=button], a, input[type=submit], input[type=button]';
  const cands = [...document.querySelectorAll(sel)];
  const visible = (el) => {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' &&
           s.display !== 'none' && r.top < innerHeight && r.bottom > 0;
  };
  const textOf = (el) => (el.innerText || el.value || '').trim().toLowerCase();
  for (const list of [rejectTexts, acceptTexts]) {
    for (const t of list) {
      for (const el of cands) {
        if (!visible(el)) continue;
        const txt = textOf(el);
        if (txt === t || (txt.length < 30 && txt.includes(t))) {
          const r = el.getBoundingClientRect();
          return {x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2), label: txt};
        }
      }
    }
  }
  return null;
}
"""


# Does a click at (x, y) land on a control that submits a form?
_SUBMIT_CLICK_JS = """
([x, y]) => {
  let node = document.elementFromPoint(x, y);
  while (node && node !== document.body) {
    const tag = node.tagName;
    const type = (node.getAttribute && (node.getAttribute('type') || '')).toLowerCase();
    if (tag === 'BUTTON' && (type === 'submit' || (type === '' && node.form)))
      return (node.innerText || node.value || 'Submit').trim().slice(0, 60);
    if (tag === 'INPUT' && (type === 'submit' || type === 'image'))
      return (node.value || 'Submit').trim().slice(0, 60);
    node = node.parentElement;
  }
  return null;
}
"""

# Would pressing Enter now submit a form? True when focus is in a text-like
# field that belongs to a form (Enter in a textarea inserts a newline instead).
_SUBMIT_ENTER_JS = """
() => {
  const el = document.activeElement;
  if (!el || el.tagName !== 'INPUT' || !el.form) return null;
  const type = (el.getAttribute('type') || 'text').toLowerCase();
  if (['button', 'submit', 'reset', 'checkbox', 'radio', 'file'].includes(type)) return null;
  return el.form.getAttribute('name') || el.form.getAttribute('id') || 'form';
}
"""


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
        # Popup/dialog bookkeeping, surfaced to the caller for logging.
        self.dismissed_dialogs: list[dict] = []
        self.popups_opened: int = 0
        self._registered_pages: set[int] = set()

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
        self._register_page(self._page)  # the initial page is not a popup
        return self

    def _register_page(self, page: Page) -> None:
        self._registered_pages.add(id(page))
        page.on("dialog", self._on_dialog)

    def _follow_newest_page(self) -> None:
        """Reconcile the active page against the context's tab list.

        Any tab we have not seen before is a popup: register it and count it.
        The agent then follows the newest live tab. Reading ``context.pages``
        directly (after ``_pump``) makes this deterministic rather than relying
        on event-dispatch timing.
        """
        live = [p for p in self.context.pages if not p.is_closed()]
        for page in live:
            if id(page) not in self._registered_pages:
                self._register_page(page)
                self.popups_opened += 1
        if live and (
            self._page is None or self._page.is_closed() or live[-1] is not self._page
        ):
            self._page = live[-1]

    def _on_dialog(self, dialog: Dialog) -> None:
        """Auto-handle JS dialogs so a modal never blocks the agent.

        Alerts and beforeunload are accepted (there is no meaningful cancel);
        confirm/prompt are dismissed, declining any action they gate.
        """
        self.dismissed_dialogs.append({"type": dialog.type, "message": dialog.message})
        try:
            if dialog.type in ("alert", "beforeunload"):
                dialog.accept()
            else:
                dialog.dismiss()
        except Exception:
            pass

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

    def submit_target_for_click(self, x: int, y: int) -> str | None:
        """If a click at (x, y) would submit a form, return a label; else None."""
        try:
            return self.page.evaluate(_SUBMIT_CLICK_JS, [x, y])
        except Exception:
            return None

    def submit_target_for_key(self, key: str) -> str | None:
        """If pressing ``key`` now would submit a form, return a label; else None."""
        if key.strip().lower() != "enter":
            return None
        try:
            name = self.page.evaluate(_SUBMIT_ENTER_JS)
        except Exception:
            return None
        return f"Enter in form '{name}'" if name else None

    def dismiss_cookies(self, max_rounds: int = 2) -> list[str]:
        """Heuristically dismiss cookie/consent banners.

        Scans for a visible button whose text matches a known reject/accept
        phrase (reject preferred) and clicks it. Runs up to ``max_rounds`` times
        for sites that stack banners. Returns the labels clicked (may be empty).
        Anything this misses is left for the model to handle visually.
        """
        clicked: list[str] = []
        for _ in range(max_rounds):
            try:
                match = self.page.evaluate(
                    _FIND_CONSENT_JS, [list(_REJECT_TEXTS), list(_ACCEPT_TEXTS)]
                )
            except Exception:
                break
            if not match:
                break
            self.page.mouse.click(match["x"], match["y"])
            self._settle()
            clicked.append(match["label"])
        return clicked

    # -- state ---------------------------------------------------------------

    def state(self) -> PageState:
        return PageState(
            url=self.page.url,
            title=self.page.title(),
            screenshot=self.page.screenshot(type="png"),
        )

    def _settle(self) -> None:
        """Wait for navigation, pump events (so popups register), follow newest."""
        try:
            self.page.wait_for_load_state(
                "load", timeout=self.config.settle_timeout * 1000
            )
        except Exception:
            pass  # no navigation happened, or the page is slow — screenshot anyway
        # wait_for_timeout pumps Playwright's event loop, unlike time.sleep, so
        # a freshly-opened popup shows up in context.pages below.
        try:
            self.page.wait_for_timeout(200)
        except Exception:
            time.sleep(0.2)
        self._follow_newest_page()
