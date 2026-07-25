"""Human confirmation for risky actions (form submissions).

The agent asks a ``Confirmer`` before executing any action it detects as a form
submission. Denials are reported back to the model so it can choose a different
action rather than silently retrying.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


class Confirmer(Protocol):
    def confirm(self, description: str) -> bool: ...


class ConsoleConfirmer:
    """Prompt the operator on stdin. Anything but y/yes is a decline."""

    def confirm(self, description: str) -> bool:
        answer = input(f"\n[confirm] About to submit a form — {description}\n  proceed? [y/N] ")
        return answer.strip().lower() in ("y", "yes")


class AutoConfirmer:
    """Approve everything — used for unattended runs (``--yes``)."""

    def confirm(self, description: str) -> bool:
        return True


@dataclass
class ScriptedConfirmer:
    """Predetermined answers for tests; records what it was asked."""

    answers: list[bool] = field(default_factory=list)
    asked: list[str] = field(default_factory=list)

    def confirm(self, description: str) -> bool:
        self.asked.append(description)
        return self.answers.pop(0) if self.answers else True
