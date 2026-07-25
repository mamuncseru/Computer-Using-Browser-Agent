"""Top-level orchestration: turn a goal into a completed, logged run."""

from __future__ import annotations

from pathlib import Path

from .agent import AgentResult, BrowserAgent, StepRecord
from .browser import BrowserSession
from .config import AgentConfig
from .confirm import AutoConfirmer, Confirmer, ConsoleConfirmer
from .llm import AnthropicClient, ModelClient
from .runlog import RunLogger, new_run_dir


def run_goal(
    goal: str,
    *,
    start_url: str | None = None,
    config: AgentConfig | None = None,
    run_name: str | None = None,
    client: ModelClient | None = None,
    confirmer: Confirmer | None = None,
    session: BrowserSession | None = None,
    on_step=None,
) -> tuple[AgentResult, Path]:
    """Run one goal end to end and return the result and its run directory.

    ``client``/``session`` can be injected for the offline demo and tests;
    otherwise a real Anthropic client and a fresh browser session are created.
    """
    config = config or AgentConfig()
    run_dir = new_run_dir(config.runs_dir, run_name)
    client = client or AnthropicClient(config.model)
    if confirmer is None:
        confirmer = AutoConfirmer() if config.auto_confirm else ConsoleConfirmer()

    owns_session = session is None
    session = session or BrowserSession(config).start()
    try:
        if start_url:
            session.navigate(start_url)
        agent = BrowserAgent(session, client, config, confirmer=confirmer)
        result = agent.run(goal, logger=RunLogger(run_dir), on_step=on_step)
    finally:
        if owns_session:
            session.close()
    return result, run_dir


def format_step(record: StepRecord) -> str:
    params = ", ".join(f"{k}={v!r}" for k, v in record.params.items())
    return f"  [{record.index:02d}] {record.action}({params}) -> {record.note}"


def format_summary(result: AgentResult, run_dir: Path, model: str) -> str:
    lines = [
        "",
        f"Goal:     {result.goal}",
        f"Outcome:  {'SUCCESS' if result.success else 'INCOMPLETE'} "
        f"({result.stopped_reason})",
        f"Summary:  {result.summary}",
        f"Steps:    {len(result.steps)}",
        f"Tokens:   {result.usage.input} in / {result.usage.output} out",
        f"Cost:     ${result.cost_usd(model):.4f}",
        f"Run dir:  {run_dir}",
    ]
    if result.artifacts:
        lines.append(f"Artifacts: {', '.join(sorted(result.artifacts))} (in {run_dir}/artifacts)")
    return "\n".join(lines)
