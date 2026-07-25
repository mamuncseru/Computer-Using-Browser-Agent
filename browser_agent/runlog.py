"""Per-run artifacts: numbered screenshots, an action log, and metadata.

A run directory looks like::

    runs/<name>/
      meta.json          goal, model, usage, cost, summary, timings
      actions.jsonl      one JSON object per executed step
      step_000.png       the view the model saw before step 0
      step_001.png       ...
      final.png          the view after the run ended
      artifacts/...      files the model produced via save_result

The action log is enough to re-execute the run without the model — see
``replay.replay``.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .agent import AgentResult, StepRecord


def new_run_dir(base: Path, name: str | None = None) -> Path:
    """Create and return a fresh run directory under ``base``."""
    name = name or datetime.now().strftime("run_%Y%m%d_%H%M%S")
    path = Path(base) / name
    path.mkdir(parents=True, exist_ok=True)
    return path


class RunLogger:
    def __init__(self, run_dir: Path):
        self.dir = Path(run_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.actions_path = self.dir / "actions.jsonl"
        self.actions_path.write_text("")  # truncate any prior log

    def log_screenshot(self, index: int, png: bytes) -> None:
        (self.dir / f"step_{index:03d}.png").write_bytes(png)

    def log_final_screenshot(self, png: bytes) -> None:
        (self.dir / "final.png").write_bytes(png)

    def log_step(self, record: "StepRecord") -> None:
        row = asdict(record)
        row["timestamp"] = time.time()
        with self.actions_path.open("a") as f:
            f.write(json.dumps(row) + "\n")

    def write_artifacts(self, artifacts: dict[str, str]) -> None:
        if not artifacts:
            return
        adir = self.dir / "artifacts"
        adir.mkdir(exist_ok=True)
        for filename, content in artifacts.items():
            # basename guards against path traversal from a model-chosen name
            safe = Path(filename).name or "artifact.txt"
            (adir / safe).write_text(content)

    def write_meta(self, result: "AgentResult", model: str, started_at: float) -> None:
        meta = {
            "goal": result.goal,
            "model": model,
            "start_url": result.start_url,
            "success": result.success,
            "summary": result.summary,
            "stopped_reason": result.stopped_reason,
            "steps": len(result.steps),
            "usage": result.usage.as_dict(),
            "cost_usd": round(result.cost_usd(model), 6),
            "artifacts": sorted(result.artifacts),
            "started_at": started_at,
            "finished_at": time.time(),
        }
        (self.dir / "meta.json").write_text(json.dumps(meta, indent=2))


def load_actions(run_dir: Path) -> list[dict]:
    """Read ``actions.jsonl`` back into a list of step dicts."""
    path = Path(run_dir) / "actions.jsonl"
    rows = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows
