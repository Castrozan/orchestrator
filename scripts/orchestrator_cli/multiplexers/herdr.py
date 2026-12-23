from __future__ import annotations

import json
import subprocess

from .herdr_command import run_herdr
from .herdr_feed import HerdrWorkspaceFeed
from .port import (
    GONE_STATUS,
    UNKNOWN_STATUS,
    Multiplexer,
    MultiplexerUnavailable,
    Pane,
    WorkspaceFeed,
)

PANE_NOT_FOUND = "pane_not_found"


def pane_reply(pane_id: str) -> dict:
    try:
        completed = run_herdr("pane", "get", pane_id)
        reply = json.loads(
            completed.stdout if completed.returncode == 0 else completed.stderr
        )
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {}
    return reply if isinstance(reply, dict) else {}


def agent_status_of(pane) -> str:
    if not isinstance(pane, dict):
        return UNKNOWN_STATUS
    if not pane.get("agent"):
        return GONE_STATUS
    return pane.get("agent_status") or UNKNOWN_STATUS


def harness_session_identifier(pane: dict) -> str | None:
    agent_session = pane.get("agent_session")
    if isinstance(agent_session, dict) and agent_session.get("kind") == "id":
        return agent_session.get("value") or None
    return None


class HerdrMultiplexer(Multiplexer):
    def live_pane(self, pane_id: str) -> Pane | None:
        pane = (pane_reply(pane_id).get("result") or {}).get("pane")
        if not isinstance(pane, dict):
            return None
        return Pane(pane.get("pane_id") or pane_id, harness_session_identifier(pane))

    def agent_status(self, pane_id: str) -> str:
        reply = pane_reply(pane_id)
        error = reply.get("error") or {}
        if error.get("code") == PANE_NOT_FOUND:
            return GONE_STATUS
        return agent_status_of((reply.get("result") or {}).get("pane"))

    def move_pane_to_new_tab(self, pane_id: str, label: str) -> str:
        try:
            completed = run_herdr(
                "pane", "move", pane_id, "--new-tab", "--label", label, "--focus"
            )
            moved = json.loads(completed.stdout)["result"]["move_result"]
        except (OSError, subprocess.TimeoutExpired, ValueError, KeyError) as failure:
            raise MultiplexerUnavailable(
                f"herdr did not move {pane_id}: {failure}"
            ) from failure
        if not moved.get("changed"):
            raise MultiplexerUnavailable(
                f"herdr did not move {pane_id}: {completed.stdout.strip()}"
            )
        return moved["pane"]["tab_id"]

    def open_workspace_feed(self, workspace: str) -> WorkspaceFeed:
        return HerdrWorkspaceFeed(workspace)
