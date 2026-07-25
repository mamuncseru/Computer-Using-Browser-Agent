"""The action vocabulary the model chooses from each turn.

Each action is exposed to the model as a tool. The model sees a screenshot and
answers with exactly one tool call; the agent executes it against the browser and
sends back the next screenshot. Coordinates are in viewport pixels (top-left
origin) on the fixed 1280x800 viewport, so they map 1:1 to the screenshot.
"""

from __future__ import annotations

# Actions that move the mouse/keyboard at a screen location.
CLICK = "click"
TYPE_TEXT = "type_text"
PRESS_KEY = "press_key"
SCROLL = "scroll"
NAVIGATE = "navigate"
GO_BACK = "go_back"
CLOSE_TAB = "close_tab"
WAIT = "wait"
SAVE_RESULT = "save_result"
DONE = "done"

# Actions that can submit a form and therefore pass through the confirmation
# gate (Phase 4). A click can submit; Enter in a field can submit.
SUBMITTING_ACTIONS = frozenset({CLICK, PRESS_KEY})


def tool_schemas() -> list[dict]:
    """Anthropic tool definitions for every action."""
    return [
        {
            "name": CLICK,
            "description": (
                "Click the mouse at a pixel coordinate in the current screenshot. "
                "Use for buttons, links, form fields, checkboxes, dropdowns — "
                "anything you would click with a mouse."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "x": {"type": "integer", "description": "X pixel, 0 (left) to 1279 (right)."},
                    "y": {"type": "integer", "description": "Y pixel, 0 (top) to 799 (bottom)."},
                    "reason": {"type": "string", "description": "What you are clicking and why."},
                },
                "required": ["x", "y"],
            },
        },
        {
            "name": TYPE_TEXT,
            "description": (
                "Type text into the element that currently has focus. Click the "
                "field first. Set clear=true to replace existing text."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "clear": {"type": "boolean", "description": "Clear the field before typing."},
                    "reason": {"type": "string"},
                },
                "required": ["text"],
            },
        },
        {
            "name": PRESS_KEY,
            "description": (
                'Press a single key, e.g. "Enter", "Tab", "Escape", "ArrowDown", '
                '"PageDown". Pressing Enter in a form field may submit the form.'
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "key": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["key"],
            },
        },
        {
            "name": SCROLL,
            "description": (
                "Scroll the page vertically. Positive dy scrolls down, negative up. "
                "Use ~600 for about one screen."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "dy": {"type": "integer", "description": "Pixels to scroll; + is down."},
                    "reason": {"type": "string"},
                },
                "required": ["dy"],
            },
        },
        {
            "name": NAVIGATE,
            "description": "Go directly to a URL.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "url": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["url"],
            },
        },
        {
            "name": GO_BACK,
            "description": "Go back to the previous page in history.",
            "input_schema": {
                "type": "object",
                "properties": {"reason": {"type": "string"}},
            },
        },
        {
            "name": CLOSE_TAB,
            "description": (
                "Close the current tab and return to the previous one. Use to back "
                "out of a popup or ad tab that opened."
            ),
            "input_schema": {
                "type": "object",
                "properties": {"reason": {"type": "string"}},
            },
        },
        {
            "name": WAIT,
            "description": "Wait a few seconds for the page to load or update, then look again.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "seconds": {"type": "number", "description": "1-15 seconds."},
                    "reason": {"type": "string"},
                },
            },
        },
        {
            "name": SAVE_RESULT,
            "description": (
                "Save a finished artifact for the user, e.g. a markdown comparison "
                "table. Call this before done() when the goal asks you to produce or "
                "save something."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": 'e.g. "flights.md"'},
                    "content": {"type": "string", "description": "Full file contents."},
                    "reason": {"type": "string"},
                },
                "required": ["filename", "content"],
            },
        },
        {
            "name": DONE,
            "description": (
                "The goal is complete (or cannot be completed). Provide a summary of "
                "what you accomplished or why you stopped."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string"},
                    "success": {"type": "boolean", "description": "Was the goal achieved?"},
                },
                "required": ["summary"],
            },
        },
    ]
