from __future__ import annotations

import json
import subprocess

from .port import AGENT_STATUSES, MultiplexerUnavailable

REX_COMMAND = ("rex", "--autostart=false")
REX_COMMAND_TIMEOUT_SECONDS = 10
NOT_FOUND_EXIT_CODE = 3
TERMINAL_BLOCK_CREATOR = "com.superlogical.terminal"
AGENT_APPLICATIONS = frozenset({"claude-code", "codex", "opencode"})
STATUS_OF_AN_UNLISTED_STATE = "idle"


class RexTargetNotFound(MultiplexerUnavailable):
    pass


def run_rex(*arguments: str) -> dict:
    try:
        completed = subprocess.run(
            [*REX_COMMAND, *arguments],
            capture_output=True,
            text=True,
            check=False,
            timeout=REX_COMMAND_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as failure:
        raise MultiplexerUnavailable(f"cannot run rex: {failure}") from failure
    if completed.returncode == NOT_FOUND_EXIT_CODE:
        raise RexTargetNotFound(completed.stderr.strip())
    if completed.returncode != 0:
        raise MultiplexerUnavailable(completed.stderr.strip())
    try:
        return json.loads(completed.stdout or "{}")
    except ValueError as failure:
        raise MultiplexerUnavailable(f"rex answered no JSON: {failure}") from failure


def call_rex(session: str, method: str, /, **arguments) -> dict:
    return run_rex("api", "call", "-s", session, method, json.dumps(arguments))


def call_block(session: str, block_id: str, method: str) -> dict:
    return call_rex(session, "block.method", block_id=block_id, method=method, args={})


def session_blocks(session: str) -> list[dict]:
    return call_rex(session, "session.list_blocks")["blocks"]


def root_record(program_status: dict) -> dict | None:
    records = program_status.get("records") or []
    return next((record for record in records if not record.get("id")), None)


def agent_application(record: dict | None) -> str | None:
    application = (record or {}).get("effective_app") or (record or {}).get("app")
    return application if application in AGENT_APPLICATIONS else None


def agent_status_of(record: dict) -> str:
    state = record.get("state")
    return state if state in AGENT_STATUSES else STATUS_OF_AN_UNLISTED_STATE
