# Concepts

This page explains the design choices behind `browser_agent`: why the model sees
only pixels, how the confirmation gate detects form submissions without exposing
the DOM to the model, how popups and cookie banners are handled, and what
`replay()` does and does not guarantee.

---

## 1. Screenshot-only state and 1:1 coordinates

Traditional browser automation scrapes the DOM and emits CSS or XPath selectors.
That breaks easily on heavily nested single-page apps, dynamic class names, or
shadow DOM trees. Here, the vision model receives only `PageState`:

- `url`: current page URL
- `title`: current document title
- `screenshot`: PNG bytes of the viewport (not full-page)

The browser context is created with a fixed viewport of **1280×800**
(`VIEWPORT_WIDTH = 1280`, `VIEWPORT_HEIGHT = 800` in `browser_agent/config.py`).
Because the screenshot has the exact same pixel dimensions as the viewport,
coordinates `(x, y)` chosen by the model from the image map 1:1 onto
`page.mouse.click(x, y)` with no rescaling or offset conversion.

`BrowserSession` still uses tiny, targeted JavaScript snippets internally for
two narrow infrastructure tasks — detecting whether an action would submit a
form, and locating visible cookie-consent buttons — but the HTML itself is never
sent to the model.

---

## 2. Single-action tool-use loop

Each turn, the model receives the current screenshot and must call **one** tool
from `actions.tool_schemas()`:

- `_parse_content()` in `browser_agent/llm.py` inspects the assistant's response
  blocks and honors only the first `tool_use` block.
- The raw assistant content blocks are appended verbatim to the message history
  so the next Anthropic API request echoes `tool_use` blocks correctly.
- After executing the action and settling the page, the resulting screenshot is
  returned inside the `tool_result` message, keeping the observation-action loop
  tightly synchronized.

If the model responds with text and no tool call, `BrowserAgent` nudges it with
`"Please call exactly one action tool to proceed."` without crashing.

---

## 3. Form-submission confirmation gate

Browsing and reading pages is low-risk; submitting forms (booking a flight,
posting a message, sending payment) is not. `SUBMITTING_ACTIONS` in
`browser_agent/actions.py` defines the two actions that can trigger a form
submission: `click` and `press_key`.

Before executing either action (unless `config.auto_confirm` is `True`),
`BrowserAgent` queries `BrowserSession`:

- **Click inspection (`_SUBMIT_CLICK_JS`)**: calls
  `document.elementFromPoint(x, y)` and walks up the ancestor chain to
  `document.body`. If it hits a `<button>` with `type="submit"` (or no `type`
  attribute inside a `<form>`) or an `<input>` with `type="submit"` or
  `type="image"`, it returns the button's label (up to 60 characters).
- **Key inspection (`_SUBMIT_ENTER_JS`)**: when `key.strip().lower() == "enter"`,
  checks `document.activeElement`. If focus is in a text-like `<input>` that
  belongs to a `<form>` (excluding `button`, `submit`, `reset`, `checkbox`,
  `radio`, `file`, and `<textarea>`), it returns `Enter in form '<name>'`.

If a submit target is detected, `self.confirmer.confirm(target)` is called:

- **Approved (`True`)**: execution proceeds normally.
- **Denied (`False`)**: the browser action is **not** executed. Instead, the
  agent returns a tool result note:
  > `Form submission '<target>' was cancelled by the user. Do not retry this submission; choose a different action or call done to stop.`

Because the denial is fed back as the step's outcome, the model observes it on
the next turn and can choose an alternative action or call `done`.

---

## 4. Popups, JS dialogs, and cookie banners

Real websites frequently interrupt automation with three kinds of obstacles:

### JS dialogs (`alert`, `confirm`, `prompt`, `beforeunload`)

Every page registered in `BrowserSession` attaches `_on_dialog` to Playwright's
`"dialog"` event:

- `alert` and `beforeunload` are **accepted** (dismissing them without hanging).
- `confirm` and `prompt` are **dismissed** (declining whatever action they
  gate).
- Every handled dialog is appended to `session.dismissed_dialogs` and annotated
  on the step's outcome note (e.g., `auto-dismissed alert dialog`).

### Popup tabs (`target="_blank"`, `window.open`)

After every action, `_settle()` calls `page.wait_for_timeout(200)` — which pumps
Playwright's event loop, unlike `time.sleep` — and then calls
`_follow_newest_page()`. Any tab in `context.pages` not previously registered is
counted in `session.popups_opened`, has `_on_dialog` attached, and becomes the
active `session.page`. If the popup is unwanted, the model can call `close_tab`
to close it and return to the previous tab (if only one tab is open, `close_tab`
safely reports `"only one tab open; nothing to close"`).

### Heuristic cookie-consent sweep

`session.dismiss_cookies(max_rounds=2)` runs at the start of `BrowserAgent.run()`
and after `navigate` and `go_back` (when `config.auto_consent=True`). It scans
visible `button`, `[role=button]`, `a`, `input[type=submit]`, and
`input[type=button]` elements whose lowercased text matches a known consent
phrase (exact match, or substring match when text length is under 30 characters):

- **Reject phrases (checked first):** `"reject all"`, `"reject"`, `"decline"`,
  `"necessary only"`, `"only necessary"`, `"no thanks"`.
- **Accept phrases (fallback):** `"accept all"`, `"accept"`, `"i agree"`,
  `"agree"`, `"allow all"`, `"got it"`, `"ok"`.

Reject is always preferred over accept when both buttons are visible. It runs up
to `max_rounds=2` times for sites that stack banners. Anything the heuristic
misses is left for the vision model to dismiss visually.

!!! note "Heuristic caveat"
    Because the accept fallback checks substring matches for short labels
    (`< 30` chars), a non-consent button whose text contains `"ok"` (for
    example, `"Book"`) can match if no reject button is present. Set
    `AgentConfig(auto_consent=False)` if you want the vision model to handle
    banners purely visually on such a page.

---

## 5. Replay semantics

`RunLogger` writes each executed step to `actions.jsonl` and the run's entry
point (`start_url`) to `meta.json`. When `replay(run_dir)` runs:

1. It navigates to `start_url` from `meta.json`.
2. It iterates through `actions.jsonl`, stopping at `done` and skipping
   `save_result` (since artifacts were already saved during the original run).
3. It executes each browser action directly via `agent._execute_browser_action()`,
   bypassing the confirmation gate (the human already approved those submissions
   during the original run) and using `_NoModel` so zero LLM calls are possible.

Replay is exact on static or deterministic pages with the same 1280×800
viewport. On dynamic live websites whose layout shifts between runs, recorded
pixel coordinates may no longer line up with the original controls.
