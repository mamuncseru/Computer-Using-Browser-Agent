"""Re-execute a recorded run in the browser without calling the model.

Replay reads ``actions.jsonl`` and dispatches each recorded browser action in
order. It never contacts the model — the recorded action stream is the whole
program. Submissions that were confirmed in the original run are replayed
directly (the human already approved them).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from . import actions
from .agent import BrowserAgent
from .browser import BrowserSession
from .config import AgentConfig
from .confirm import AutoConfirmer
from .llm import ModelClient, ModelTurn
from .runlog import load_actions


class _NoModel(ModelClient):
    """A model client that refuses to be called — replay must not use the model."""

    def complete(self, *, system, messages, tools, max_tokens) -> ModelTurn:  # pragma: no cover
        raise RuntimeError("replay must not call the model")


@dataclass
class ReplayStep:
    action: str
    params: dict
    note: str
    url_after: str


@dataclass
class ReplayResult:
    steps: list[ReplayStep] = field(default_factory=list)


def replay(
    run_dir: Path,
    config: AgentConfig | None = None,
    session: BrowserSession | None = None,
) -> ReplayResult:
    """Replay a recorded run and return what each step did.

    If ``session`` is given, it is used as-is and left open (the caller owns its
    lifecycle); otherwise a fresh headless session is created and closed here.
    """
    records = load_actions(run_dir)
    config = config or AgentConfig()
    result = ReplayResult()

    meta_path = Path(run_dir) / "meta.json"
    start_url = ""
    if meta_path.exists():
        start_url = json.loads(meta_path.read_text()).get("start_url", "")

    owns_session = session is None
    session = session or BrowserSession(config).start()
    try:
        agent = BrowserAgent(session, _NoModel(), config, confirmer=AutoConfirmer())
        if start_url:
            session.navigate(start_url)  # re-establish the run's entry point
        for row in records:
            name = row["action"]
            params = row.get("params", {})
            if name == actions.DONE:
                break
            if name == actions.SAVE_RESULT:
                continue  # artifact was written to disk during the original run
            outcome = agent._execute_browser_action(name, params)
            result.steps.append(
                ReplayStep(
                    action=name,
                    params=params,
                    note=outcome.note,
                    url_after=session.page.url,
                )
            )
    finally:
        if owns_session:
            session.close()
    return result
