"""Command-line interface: ``python -m browser_agent {run,replay}``."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .config import AgentConfig
from .replay import replay
from .runner import format_step, format_summary, run_goal


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--headless", dest="headless", action="store_true", default=True,
                   help="run Chromium headless (default)")
    p.add_argument("--headed", dest="headless", action="store_false",
                   help="show the browser window")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="browser_agent", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run a natural-language goal")
    run.add_argument("goal", help='e.g. "find the 3 cheapest flights PHL to SFO next month"')
    run.add_argument("--url", default=None, help="starting page URL")
    run.add_argument("--model", default=AgentConfig.model)
    run.add_argument("--max-steps", type=int, default=AgentConfig.max_steps)
    run.add_argument("--name", default=None, help="name for the run directory")
    run.add_argument("--runs-dir", default="runs")
    run.add_argument("--yes", action="store_true",
                     help="auto-confirm form submissions (unattended)")
    _add_common(run)

    rep = sub.add_parser("replay", help="re-execute a recorded run without the model")
    rep.add_argument("run_dir", help="path to a runs/<name> directory")
    _add_common(rep)

    return parser


def _cmd_run(args) -> int:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "error: ANTHROPIC_API_KEY is not set. Live runs need an API key.\n"
            "For an offline walkthrough with a scripted model, see examples/offline_demo.py.",
            file=sys.stderr,
        )
        return 2

    config = AgentConfig(
        model=args.model,
        max_steps=args.max_steps,
        headless=args.headless,
        runs_dir=Path(args.runs_dir),
        auto_confirm=args.yes,
    )
    print(f"Running goal: {args.goal}")
    result, run_dir = run_goal(
        args.goal, start_url=args.url, config=config, run_name=args.name,
        on_step=lambda r: print(format_step(r)),
    )
    print(format_summary(result, run_dir, config.model))
    return 0 if result.success else 1


def _cmd_replay(args) -> int:
    config = AgentConfig(headless=args.headless)
    result = replay(Path(args.run_dir), config)
    print(f"Replayed {len(result.steps)} action(s) from {args.run_dir}:")
    for s in result.steps:
        print(f"  {s.action} -> {s.note}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run":
        return _cmd_run(args)
    if args.command == "replay":
        return _cmd_replay(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
