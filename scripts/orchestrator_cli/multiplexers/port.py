from __future__ import annotations

import abc
import json
from dataclasses import dataclass

UNKNOWN_STATUS = "unknown"
GONE_STATUS = "gone"
AGENT_STATUSES = frozenset({"working", "idle", "done", "blocked"})

AGENT_STARTED = "started"
AGENT_EXITED = "exited"
STATUS_CHANGED = "status-changed"


class MultiplexerUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Pane:
    pane_id: str
    session_identifier: str | None = None


@dataclass(frozen=True)
class AgentPane:
    pane_id: str
    status: str


@dataclass(frozen=True)
class PaneEvent:
    kind: str
    pane_id: str
    status: str = UNKNOWN_STATUS
    title: str = ""


class WorkspaceFeed(abc.ABC):
    @abc.abstractmethod
    def agent_panes(self) -> list[AgentPane]: ...

    @abc.abstractmethod
    def follow(self, pane_id: str) -> None: ...

    @abc.abstractmethod
    def next_events(self, timeout_seconds: float) -> list[PaneEvent]: ...

    @abc.abstractmethod
    def close(self) -> None: ...


class Multiplexer(abc.ABC):
    @abc.abstractmethod
    def live_pane(self, pane_id: str) -> Pane | None: ...

    @abc.abstractmethod
    def agent_status(self, pane_id: str) -> str: ...

    @abc.abstractmethod
    def move_pane_to_new_tab(self, pane_id: str, label: str) -> str: ...

    @abc.abstractmethod
    def open_workspace_feed(self, workspace: str) -> WorkspaceFeed: ...


def decoded_messages(buffer: bytes) -> tuple[list[dict], bytes]:
    *complete_lines, remainder = buffer.split(b"\n")
    messages = []
    for line in complete_lines:
        try:
            messages.append(json.loads(line))
        except ValueError:
            continue
    return messages, remainder
