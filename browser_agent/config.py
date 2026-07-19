"""Configuration for the browser agent."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

VIEWPORT_WIDTH = 1280
VIEWPORT_HEIGHT = 800


@dataclass
class AgentConfig:
    model: str = "claude-opus-4-8"
    max_steps: int = 40
    max_tokens: int = 4096
    viewport_width: int = VIEWPORT_WIDTH
    viewport_height: int = VIEWPORT_HEIGHT
    headless: bool = True
    runs_dir: Path = field(default_factory=lambda: Path("runs"))
    # Auto-dismiss cookie banners / JS dialogs (Phase 3).
    auto_consent: bool = True
    # Skip the human confirmation gate on form submissions (Phase 4).
    auto_confirm: bool = False
    # Seconds to wait for the page to settle after an action.
    settle_timeout: float = 5.0
