from __future__ import annotations

import os
import selectors
import subprocess

from .port import (
    AGENT_EXITED,
    AGENT_STARTED,
    STATUS_CHANGED,
    AgentPane,
    MultiplexerUnavailable,
    PaneEvent,
    WorkspaceFeed,
    decoded_messages,
)
from .rex_api import (
    REX_COMMAND,
    REX_COMMAND_TIMEOUT_SECONDS,
    TERMINAL_BLOCK_CREATOR,
    RexTargetNotFound,
    agent_application,
    agent_status_of,
    call_block,
    root_record,
    session_blocks,
)

ROOT_RECORD_ID = ""
REMOVALS_THAT_KEEP_THE_PROGRAM = frozenset({"reset", "evicted"})


def event_stream(workspace: str) -> subprocess.Popen:
    try:
        return subprocess.Popen(
            [*REX_COMMAND, "events", "-s", workspace, "--json"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as failure:
        raise MultiplexerUnavailable(f"cannot run rex: {failure}") from failure


class SessionAgents:
    def __init__(self):
        self.status_of: dict[str, str] = {}
        self.title_of: dict[str, str] = {}

    def events_from(self, message: dict) -> list[PaneEvent]:
        event = (message.get("payload") or {}).get("event") or {}
        payload = event.get("payload") or {}
        block_id = payload.get("block_id")
        if event.get("type") == "block_closed":
            return self._exited(block_id)
        if event.get("type") != "block_event":
            return []
        detail = payload.get("payload") or {}
        if payload.get("name") == "title_changed":
            self.title_of[block_id] = detail.get("title") or ""
        if payload.get("name") == "program_status_changed":
            return self._reported(block_id, detail)
        if payload.get("name") == "program_status_removed":
            return self._removed(block_id, detail)
        return []

    def _reported(self, block_id: str, detail: dict) -> list[PaneEvent]:
        record = detail.get("record") or {}
        application = agent_application(record)
        if detail.get("id") != ROOT_RECORD_ID or application is None:
            return []
        status = agent_status_of(record)
        started = block_id not in self.status_of
        if self.status_of.get(block_id) == status:
            return []
        self.status_of[block_id] = status
        title = self.title_of.get(block_id) or application
        changed = PaneEvent(STATUS_CHANGED, block_id, status, title)
        return [PaneEvent(AGENT_STARTED, block_id), changed] if started else [changed]

    def _removed(self, block_id: str, detail: dict) -> list[PaneEvent]:
        if ROOT_RECORD_ID not in (detail.get("ids") or []):
            return []
        if detail.get("reason") in REMOVALS_THAT_KEEP_THE_PROGRAM:
            return []
        return self._exited(block_id)

    def _exited(self, block_id: str) -> list[PaneEvent]:
        if self.status_of.pop(block_id, None) is None:
            return []
        return [PaneEvent(AGENT_EXITED, block_id)]


class RexWorkspaceFeed(WorkspaceFeed):
    def __init__(self, workspace: str):
        self.workspace = workspace
        self.agents = SessionAgents()
        self.buffer = b""
        self.messages: list[dict] = []
        self.session_is_closed = False
        self.stream = event_stream(workspace)
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.stream.stdout, selectors.EVENT_READ)
        try:
            if not self._receive(REX_COMMAND_TIMEOUT_SECONDS):
                raise MultiplexerUnavailable(f"rex sent no events for {workspace}")
        except MultiplexerUnavailable:
            self.close()
            raise

    def agent_panes(self) -> list[AgentPane]:
        panes = []
        for block in session_blocks(self.workspace):
            if block["creator_name"] != TERMINAL_BLOCK_CREATOR:
                continue
            block_id = block["block_id"]
            try:
                record = root_record(call_block(block_id, block_id, "program_status"))
                title = call_block(block_id, block_id, "title").get("title") or ""
            except RexTargetNotFound:
                continue
            if agent_application(record):
                panes.append(AgentPane(block_id, agent_status_of(record)))
                self.agents.title_of[block_id] = title
        self.agents.status_of = {pane.pane_id: pane.status for pane in panes}
        return panes

    def follow(self, pane_id: str) -> None:
        return None

    def next_events(self, timeout_seconds: float) -> list[PaneEvent]:
        if self.session_is_closed:
            raise MultiplexerUnavailable(f"rex session {self.workspace} was closed")
        if not self.messages:
            self._receive(timeout_seconds)
        messages, self.messages = self.messages, []
        self.session_is_closed = any(
            message.get("type") == "session_destroyed" for message in messages
        )
        return [
            event for message in messages for event in self.agents.events_from(message)
        ]

    def close(self) -> None:
        self.selector.close()
        self.stream.terminate()
        self.stream.stdout.close()
        self.stream.stderr.close()
        self.stream.wait()

    def _receive(self, timeout_seconds: float) -> bool:
        if not self.selector.select(timeout=timeout_seconds):
            return False
        chunk = os.read(self.stream.stdout.fileno(), 65536)
        if not chunk:
            reason = self.stream.stderr.read().decode(errors="replace").strip()
            raise MultiplexerUnavailable(
                f"rex stopped streaming the events of {self.workspace}: {reason}"
            )
        messages, self.buffer = decoded_messages(self.buffer + chunk)
        self.messages += messages
        return True
