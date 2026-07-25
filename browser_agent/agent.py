"""The agent loop: screenshot -> model -> one action -> screenshot -> ...

Each turn the model receives the current screenshot plus the page url/title and
answers with exactly one action tool call. The agent executes it against the
browser and feeds back the resulting screenshot, until the model calls ``done``
(or the step cap is hit).
"""

from __future__ import annotations

import base64
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from . import actions
from .browser import BrowserSession, PageState
from .config import AgentConfig
from .confirm import ConsoleConfirmer, Confirmer
from .llm import ModelClient, TokenUsage
from .runlog import RunLogger

SYSTEM_PROMPT = """\
You are a browser agent. You operate a real Chromium browser by looking at
screenshots and choosing one action at a time, the way a person would.

You never see HTML — only the screenshot, the page URL, and the page title.
The viewport is exactly {width}x{height} pixels. Coordinates you give are in
screenshot pixels: (0,0) is the top-left corner, ({xmax},{ymax}) is bottom-right.

Rules:
- Every turn, call exactly ONE action tool. Do not describe an action without
  calling its tool.
- Look carefully at the screenshot before acting. Click precisely on the center
  of the target element.
- To type into a field you must click it first, then use type_text.
- If content is below the fold, scroll to reveal it before acting on it.
- If a cookie/consent banner or popup blocks the page, dismiss it first.
- When the goal asks you to produce or save something (e.g. a comparison table),
  build it with save_result before calling done.
- Call done when the goal is achieved or genuinely cannot be achieved, with a
  short honest summary.

Work efficiently: take the action that makes progress, don't re-explore what you
already know."""


@dataclass
class StepRecord:
    index: int
    action: str
    params: dict[str, Any]
    reason: str
    url_before: str
    url_after: str
    note: str


@dataclass
class AgentResult:
    goal: str
    success: bool
    summary: str
    start_url: str = ""
    steps: list[StepRecord] = field(default_factory=list)
    artifacts: dict[str, str] = field(default_factory=dict)
    usage: TokenUsage = field(default_factory=TokenUsage)
    stopped_reason: str = "done"  # "done" | "max_steps" | "error"

    def cost_usd(self, model: str) -> float:
        return self.usage.cost_usd(model)


class BrowserAgent:
    def __init__(
        self,
        session: BrowserSession,
        client: ModelClient,
        config: AgentConfig | None = None,
        confirmer: Confirmer | None = None,
    ):
        self.session = session
        self.client = client
        self.config = config or AgentConfig()
        self.confirmer = confirmer or ConsoleConfirmer()

    # -- prompt / message construction --------------------------------------

    def _system(self) -> str:
        return SYSTEM_PROMPT.format(
            width=self.config.viewport_width,
            height=self.config.viewport_height,
            xmax=self.config.viewport_width - 1,
            ymax=self.config.viewport_height - 1,
        )

    @staticmethod
    def _screenshot_blocks(state: PageState, header: str) -> list[dict]:
        b64 = base64.standard_b64encode(state.screenshot).decode("ascii")
        return [
            {"type": "text", "text": f"{header}\nURL: {state.url}\nTitle: {state.title}"},
            {
                "type": "image",
                "source": {"type": "base64", "media_type": "image/png", "data": b64},
            },
        ]

    # -- the loop ------------------------------------------------------------

    def run(
        self,
        goal: str,
        logger: RunLogger | None = None,
        on_step: "Callable[[StepRecord], None] | None" = None,
    ) -> AgentResult:
        started_at = time.time()
        result = AgentResult(goal=goal, success=False, summary="")
        if self.config.auto_consent:
            self.session.dismiss_cookies()
        result.start_url = self.session.page.url
        state = self.session.state()
        messages: list[dict] = [
            {
                "role": "user",
                "content": self._screenshot_blocks(
                    state, f"GOAL: {goal}\n\nHere is the current browser view."
                ),
            }
        ]

        for step in range(self.config.max_steps):
            if logger is not None:
                logger.log_screenshot(step, state.screenshot)
            turn = self.client.complete(
                system=self._system(),
                messages=messages,
                tools=actions.tool_schemas(),
                max_tokens=self.config.max_tokens,
            )
            result.usage = result.usage + turn.usage
            messages.append({"role": "assistant", "content": turn.assistant_content})

            if turn.tool_use is None:
                # Model answered without an action; nudge it and continue.
                messages.append(
                    {
                        "role": "user",
                        "content": "Please call exactly one action tool to proceed.",
                    }
                )
                continue

            tool = turn.tool_use
            url_before = self.session.page.url
            outcome = self._execute(tool.name, tool.input, result)

            record = StepRecord(
                index=step,
                action=tool.name,
                params={k: v for k, v in tool.input.items() if k != "reason"},
                reason=tool.input.get("reason", turn.text),
                url_before=url_before,
                url_after=self.session.page.url if not outcome.terminal else url_before,
                note=outcome.note,
            )
            result.steps.append(record)
            if logger is not None:
                logger.log_step(record)
            if on_step is not None:
                on_step(record)

            if outcome.terminal:
                result.success = outcome.success
                result.summary = outcome.note
                result.stopped_reason = "done"
                return self._finalize(result, logger, started_at)

            # Feed the resulting screenshot back as the tool result.
            state = self.session.state()
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tool.id,
                            "content": self._screenshot_blocks(
                                state, f"Result of {tool.name}: {outcome.note}"
                            ),
                        }
                    ],
                }
            )

        result.summary = "Reached the step limit before completing the goal."
        result.stopped_reason = "max_steps"
        return self._finalize(result, logger, started_at)

    def _finalize(
        self, result: AgentResult, logger: RunLogger | None, started_at: float
    ) -> AgentResult:
        if logger is not None:
            try:
                logger.log_final_screenshot(self.session.state().screenshot)
            except Exception:
                pass  # page may be gone; metadata still worth writing
            logger.write_artifacts(result.artifacts)
            logger.write_meta(result, self.config.model, started_at)
        return result

    # -- action execution ----------------------------------------------------

    def _execute(self, name: str, params: dict, result: AgentResult) -> "Outcome":
        """Dispatch one action. Later phases wrap this for consent/confirmation."""
        if name == actions.DONE:
            return Outcome(
                note=params.get("summary", "done"),
                terminal=True,
                success=bool(params.get("success", True)),
            )
        if name == actions.SAVE_RESULT:
            result.artifacts[params["filename"]] = params["content"]
            return Outcome(note=f"saved {params['filename']} ({len(params['content'])} chars)")

        # Confirmation gate: if this action would submit a form, ask the human
        # first. A decline is fed back to the model so it can re-plan.
        if name in actions.SUBMITTING_ACTIONS and not self.config.auto_confirm:
            target = self._submit_target(name, params)
            if target is not None and not self.confirmer.confirm(target):
                return Outcome(
                    note=(
                        f"Form submission '{target}' was cancelled by the user. "
                        "Do not retry this submission; choose a different action or "
                        "call done to stop."
                    )
                )

        # Browser action: run it, then annotate any popups/dialogs it triggered.
        before_dialogs = len(self.session.dismissed_dialogs)
        before_popups = self.session.popups_opened
        outcome = self._execute_browser_action(name, params)
        extras: list[str] = []
        for d in self.session.dismissed_dialogs[before_dialogs:]:
            extras.append(f"auto-dismissed {d['type']} dialog")
        if self.session.popups_opened > before_popups:
            extras.append("followed newly opened tab")
        if extras:
            outcome.note += " (" + "; ".join(extras) + ")"
        return outcome

    def _execute_browser_action(self, name: str, params: dict) -> "Outcome":
        s = self.session
        if name == actions.CLICK:
            s.click(int(params["x"]), int(params["y"]))
            return Outcome(note=f"clicked ({params['x']}, {params['y']})")
        if name == actions.TYPE_TEXT:
            s.type_text(params["text"], clear=bool(params.get("clear", False)))
            return Outcome(note=f"typed {len(params['text'])} chars")
        if name == actions.PRESS_KEY:
            s.press_key(params["key"])
            return Outcome(note=f"pressed {params['key']}")
        if name == actions.SCROLL:
            s.scroll(int(params["dy"]))
            return Outcome(note=f"scrolled {params['dy']}px")
        if name == actions.NAVIGATE:
            s.navigate(params["url"])
            return Outcome(note=f"navigated to {params['url']}{self._consent_note()}")
        if name == actions.GO_BACK:
            s.go_back()
            return Outcome(note=f"went back{self._consent_note()}")
        if name == actions.WAIT:
            s.wait(float(params.get("seconds", 2)))
            return Outcome(note="waited")
        if name == actions.CLOSE_TAB:
            return self._close_tab()
        return Outcome(note=f"unknown action {name}", success=False)

    def _submit_target(self, name: str, params: dict) -> str | None:
        if name == actions.CLICK:
            return self.session.submit_target_for_click(int(params["x"]), int(params["y"]))
        if name == actions.PRESS_KEY:
            return self.session.submit_target_for_key(params["key"])
        return None

    def _consent_note(self) -> str:
        if not self.config.auto_consent:
            return ""
        clicked = self.session.dismiss_cookies()
        return f"; dismissed consent [{', '.join(clicked)}]" if clicked else ""

    def _close_tab(self) -> "Outcome":
        live = [p for p in self.session.context.pages if not p.is_closed()]
        if len(live) <= 1:
            return Outcome(note="only one tab open; nothing to close")
        self.session.page.close()
        self.session._settle()  # follows the newest remaining live tab
        return Outcome(note="closed tab")


@dataclass
class Outcome:
    note: str
    terminal: bool = False
    success: bool = True
