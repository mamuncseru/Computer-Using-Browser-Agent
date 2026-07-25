import subprocess
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parent.parent / "examples" / "offline_demo.py"


def test_offline_demo_runs_end_to_end():
    # Run in a subprocess: the demo starts its own Playwright, which cannot share
    # a thread with the session-scoped browser fixture.
    proc = subprocess.run(
        [sys.executable, str(DEMO)], capture_output=True, text=True, timeout=120
    )
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert "Outcome:  SUCCESS" in out
    assert "auto-dismissed via 'reject'" in out
    assert "CONFIRMATION GATE" in out
    assert "DL789" in out  # cheapest flight in the saved table
    assert "Replay reproduced the search submit" in out
