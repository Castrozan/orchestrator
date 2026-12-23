from __future__ import annotations

import json
import os
import selectors
import socket
import subprocess
from pathlib import Path

from .herdr_command import run_herdr
from .port import (
    AGENT_EXITED,
    AGENT_STARTED,
    STATUS_CHANGED,
    UNKNOWN_STATUS,
    AgentPane,
    MultiplexerUnavailable,
    PaneEvent,
    WorkspaceFeed,
    decoded_messages,
)

STATUS_CHANGED_MESSAGE = "pane.agent_status_changed"
WORKSPACE_MESSAGE_KINDS = {
    "pane.agent_detected": AGENT_STARTED,
    "pane.exited": AGENT_EXITED,
    "pane.closed": AGENT_EXITED,
}
EVENT_KINDS = {STATUS_CHANGED_MESSAGE: STATUS_CHANGED, **WORKSPACE_MESSAGE_KINDS}


def workspace_panes(workspace: str) -> list[dict]:
    try:
        completed = run_herdr("pane", "list", "--workspace", workspace)
        return json.loads(completed.stdout)["result"]["panes"]
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError) as failure:
        raise MultiplexerUnavailable(
            f"cannot list panes of {workspace}: {failure}"
        ) from failure


def herdr_socket_path() -> Path:
    explicit_path = os.environ.get("HERDR_SOCKET_PATH")
    if explicit_path:
        return Path(explicit_path)
    configuration_directory = Path.home() / ".config" / "herdr"
    session = os.environ.get("HERDR_SESSION")
    if session:
        return configuration_directory / "sessions" / session / "herdr.sock"
    return configuration_directory / "herdr.sock"


def subscribed_socket(subscriptions: list[dict]) -> socket.socket:
    socket_path = herdr_socket_path()
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        connection.connect(str(socket_path))
    except OSError as failure:
        connection.close()
        raise MultiplexerUnavailable(
            f"cannot reach herdr at {socket_path}: {failure}"
        ) from failure
    request = {
        "id": "orchestrator-watch",
        "method": "events.subscribe",
        "params": {"subscriptions": subscriptions},
    }
    connection.sendall((json.dumps(request) + "\n").encode())
    return connection


def pane_event(message: dict, workspace: str) -> PaneEvent | None:
    data = message.get("data") or {}
    kind = EVENT_KINDS.get(message.get("event"))
    if kind is None or data.get("workspace_id") != workspace:
        return None
    return PaneEvent(
        kind,
        data["pane_id"],
        data.get("agent_status") or UNKNOWN_STATUS,
        data.get("title") or data.get("agent") or "",
    )


class HerdrWorkspaceFeed(WorkspaceFeed):
    def __init__(self, workspace: str):
        self.workspace = workspace
        self.selector = selectors.DefaultSelector()
        self.buffers: dict[int, bytes] = {}
        self._subscribe([{"type": message} for message in WORKSPACE_MESSAGE_KINDS])

    def agent_panes(self) -> list[AgentPane]:
        return [
            AgentPane(pane["pane_id"], pane.get("agent_status") or UNKNOWN_STATUS)
            for pane in workspace_panes(self.workspace)
            if pane.get("agent")
        ]

    def follow(self, pane_id: str) -> None:
        self._subscribe([{"type": STATUS_CHANGED_MESSAGE, "pane_id": pane_id}])

    def next_events(self, timeout_seconds: float) -> list[PaneEvent]:
        ready = self.selector.select(timeout=timeout_seconds)
        return [event for key, _ in ready for event in self._read(key.fileobj)]

    def close(self) -> None:
        for key in list(self.selector.get_map().values()):
            key.fileobj.close()
        self.selector.close()

    def _subscribe(self, subscriptions: list[dict]) -> None:
        connection = subscribed_socket(subscriptions)
        self.buffers[connection.fileno()] = b""
        self.selector.register(connection, selectors.EVENT_READ)

    def _read(self, connection: socket.socket) -> list[PaneEvent]:
        chunk = connection.recv(65536)
        if not chunk:
            self.selector.unregister(connection)
            connection.close()
            return []
        messages, self.buffers[connection.fileno()] = decoded_messages(
            self.buffers[connection.fileno()] + chunk
        )
        events = (pane_event(message, self.workspace) for message in messages)
        return [event for event in events if event is not None]
