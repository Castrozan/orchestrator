from __future__ import annotations

import subprocess

HERDR_COMMAND_TIMEOUT_SECONDS = 5


def run_herdr(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["herdr", *arguments],
        capture_output=True,
        text=True,
        check=False,
        timeout=HERDR_COMMAND_TIMEOUT_SECONDS,
    )
